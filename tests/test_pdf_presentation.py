"""Opening PDFs, stepping through their pages, and remembering them."""
import json
import os
import struct
import zlib
from pathlib import Path

import pytest

import config
from helpers import AS_STATE, make_pdf
from services import pdf_service
from services.presentation_service import load_history, load_presentation

RED, GREEN, BLUE = "1 0 0", "0 1 0", "0 0 1"
OTHER_DEVICE = {"REMOTE_ADDR": "192.168.1.30"}


@pytest.fixture
def slides(tmp_path):
    """Three landscape pages."""
    return make_pdf(tmp_path / "Slides.pdf", (1600, 900, RED), (1600, 900, GREEN), (1600, 900, BLUE))


@pytest.fixture
def open_pdf(act):
    return lambda path: act("/presentation", path=path)


def saved():
    return json.loads(Path(config.PRESENTATION_PATH).read_text(encoding="utf-8"))


def write_saved(content):
    Path(config.PRESENTATION_PATH).write_bytes(content if isinstance(content, bytes) else content.encode())


def read_png(data):
    """Return a PNG's width, height and first pixel."""
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", data[16:24])
    length = struct.unpack(">I", data[33:37])[0]
    assert data[37:41] == b"IDAT"
    rows = zlib.decompress(data[41:41 + length])
    assert len(rows) == height * (width * 3 + 1)
    return width, height, tuple(rows[1:4])


# ---------- Opening and saving ----------

def test_open(open_pdf, slides):
    state = open_pdf(slides)
    assert not state["error"]
    assert state["message"] == "✅ Opened: Slides.pdf"
    [entry] = saved()["presentations"]
    assert entry == saved()["current"] == {"id": entry["id"], "path": slides, "name": "Slides.pdf", "page": 1, "page_count": 3}


def test_steps_are_saved_and_stop_at_the_ends(act, open_pdf, slides):
    open_pdf(slides)
    pages = []
    for step in ("previous", "next", "next", "next", "previous"):
        act(f"/presentation/{step}")
        pages.append(saved()["presentations"][0]["page"])
    assert pages == [1, 2, 3, 3, 2]


@pytest.mark.parametrize("clicks, previous_disabled, next_disabled", [(0, True, False), (1, False, False), (2, False, True)])
def test_buttons_are_disabled_at_the_ends(act, client, open_pdf, slides, clicks, previous_disabled, next_disabled):
    open_pdf(slides)
    for _ in range(clicks):
        act("/presentation/next")
    markup = client.get("/presentation", headers=AS_STATE).json["panels"]["current"]
    before_next, next_button = markup.split('id="next-button"')
    previous_button = before_next.split('id="prev-button"')[1]
    assert ("\n        disabled\n" in previous_button) == previous_disabled
    assert ("\n        disabled\n" in next_button) == next_disabled


def test_nothing_open(act):
    state = act("/presentation/next")
    assert state["error"] and "Please choose a PDF." in state["message"]
    assert not state["panels"]["current"].strip()
    assert "Opened presentations will appear here." in state["panels"]["history"]


# ---------- History ----------

def test_reopening_restores_the_last_page_without_a_duplicate(act, open_pdf, slides, tmp_path):
    open_pdf(slides)
    act("/presentation/next")
    other = make_pdf(tmp_path / "Other.pdf", (600, 800, RED))
    open_pdf(other)
    assert [item["name"] for item in load_history()] == ["Other.pdf", "Slides.pdf"]

    act("/presentation/reopen", id=load_history()[1]["id"])
    assert [item["name"] for item in load_history()] == ["Slides.pdf", "Other.pdf"]
    assert load_presentation()["page"] == 2

    open_pdf(os.path.join(tmp_path, "..", tmp_path.name, "Slides.pdf"))
    assert len(load_history()) == 2
    assert load_presentation()["page"] == 2


def test_same_name_in_another_folder_is_separate(open_pdf, slides, tmp_path):
    (tmp_path / "old").mkdir()
    open_pdf(slides)
    open_pdf(make_pdf(tmp_path / "old" / "Slides.pdf", (600, 800, RED)))
    assert len(load_history()) == 2


def test_history_is_limited(open_pdf, tmp_path):
    for i in range(config.PRESENTATION_HISTORY_LIMIT + 2):
        open_pdf(make_pdf(tmp_path / f"{i}.pdf", (600, 800, RED)))
    names = [item["name"] for item in load_history()]
    assert len(names) == config.PRESENTATION_HISTORY_LIMIT
    assert names[0] == f"{config.PRESENTATION_HISTORY_LIMIT + 1}.pdf"


def test_clearing_the_presentation_keeps_the_history(act, client, open_pdf, slides):
    open_pdf(slides)
    act("/presentation/next")
    state = act("/presentation/clear")
    assert state["message"] == "🧹 Cleared current presentation."
    assert not state["panels"]["current"].strip()
    assert "Page 2 of 3" in state["panels"]["history"]
    assert not client.get("/presentation/display", headers=AS_STATE).json["html"].strip()
    act("/presentation/reopen", id=load_history()[0]["id"])
    assert load_presentation()["page"] == 2


def test_clearing_the_history_keeps_the_presentation(act, client, open_pdf, slides):
    open_pdf(slides)
    state = act("/presentation/history/clear")
    assert state["message"] == "🧹 Cleared history."
    assert "Opened presentations will appear here." in state["panels"]["history"]
    act("/presentation/next")
    assert load_presentation()["page"] == 2
    assert load_history() == []
    assert picture(client, 2).status_code == 200
    open_pdf(slides)
    assert [item["page"] for item in load_history()] == [2]


def test_clearing_with_nothing_open(act):
    assert not act("/presentation/clear")["error"]
    assert not act("/presentation/history/clear")["error"]


def test_reopening_something_unknown(act):
    assert "no longer in the history" in act("/presentation/reopen", id="nope")["message"]


# ---------- Files that cannot be used ----------

@pytest.mark.parametrize("path", ["", "Slides.pdf"])
def test_a_full_path_is_needed(open_pdf, path):
    assert "Please choose a PDF." in open_pdf(path)["message"]


def test_missing_and_invalid_files_are_rejected(open_pdf, slides, tmp_path):
    open_pdf(slides)
    text = tmp_path / "notes.pdf"
    text.write_text("This is not a PDF.")
    assert "cannot be found" in open_pdf(str(tmp_path / "gone.pdf"))["message"]
    assert "cannot be opened" in open_pdf(str(text))["message"]
    assert "cannot be opened" in open_pdf(str(tmp_path))["message"]
    assert [item["name"] for item in load_history()] == ["Slides.pdf"]


def test_a_file_deleted_while_open(act, client, open_pdf, slides):
    open_pdf(slides)
    os.remove(slides)
    assert "cannot be found" in client.get("/presentation", headers=AS_STATE).json["panels"]["current"]
    assert "cannot be found" in act("/presentation/next")["message"]
    assert not client.get("/presentation/display", headers=AS_STATE).json["html"].strip()
    assert client.get("/presentation").status_code == client.get("/presentation/display").status_code == 200


def test_a_file_that_becomes_shorter(act, open_pdf, slides):
    open_pdf(slides)
    act("/presentation/next")
    act("/presentation/next")
    make_pdf(slides, (1600, 900, RED), (1600, 900, GREEN))
    assert (load_presentation()["page"], load_presentation()["page_count"]) == (2, 2)
    act("/presentation/previous")
    assert load_presentation()["page"] == 1


@pytest.mark.parametrize("content", [
    "", "{", "[]", "null", "3", b"\xff\xfe\x00", '{"presentations": 5}', '{"current": [], "presentations": [null, {}]}',
    '{"current": "a", "presentations": [{"id": "a", "path": "/a.pdf", "name": "a", "page": "2", "page_count": 3}]}',
    '{"current": "a", "presentations": [{"id": "a", "path": "/a.pdf", "name": "a", "page": 0, "page_count": 3}]}',
])
def test_damaged_data_is_ignored(client, open_pdf, slides, content):
    write_saved(content)
    assert client.get("/presentation").status_code == 200
    assert client.get("/presentation/display").status_code == 200
    assert load_history() == []
    assert not open_pdf(slides)["error"]
    assert len(load_history()) == 1


def test_a_saved_page_past_the_end(open_pdf, slides):
    open_pdf(slides)
    data = saved()
    data["current"]["page"] = 99
    write_saved(json.dumps(data))
    assert load_presentation()["page"] == 3


# ---------- Page pictures ----------

def picture(client, page, size=320, presentation_id=None):
    presentation_id = presentation_id or load_presentation()["id"]
    return client.get(f"/presentation/{presentation_id}/pages/{page}?size={size}")


def test_pictures_keep_the_proportions_of_each_page(client, open_pdf, tmp_path):
    open_pdf(make_pdf(tmp_path / "Mixed.pdf", (1600, 900, RED), (600, 800, GREEN), (500, 500, BLUE)))
    assert read_png(picture(client, 1).data) == (320, 180, (255, 0, 0))
    assert read_png(picture(client, 2).data) == (240, 320, (0, 255, 0))
    assert read_png(picture(client, 3).data) == (320, 320, (0, 0, 255))


@pytest.mark.parametrize("number", [0, 4, 999999999999])
def test_no_picture_outside_the_pages(client, open_pdf, slides, number):
    open_pdf(slides)
    assert picture(client, number).status_code == 404


def test_picture_size_is_limited(client, open_pdf, slides):
    open_pdf(slides)
    assert read_png(picture(client, 1, size=1).data)[0] == pdf_service.SMALLEST_IMAGE
    assert read_png(picture(client, 1, size=10 ** 9).data)[0] == pdf_service.LARGEST_IMAGE


def test_only_presentations_in_the_history_have_pictures(client):
    assert picture(client, 1, presentation_id="nope").status_code == 404


def test_the_file_is_read_again_only_after_it_changes(client, open_pdf, slides, monkeypatch):
    opened = []
    open_file = pdf_service._open_pdf
    monkeypatch.setattr(pdf_service, "_open_pdf", lambda path: opened.append(path) or open_file(path))
    open_pdf(slides)
    for _ in range(3):
        picture(client, 1)
        load_presentation()
    assert len(opened) == 2  # Once to count the pages and once to draw one.
    make_pdf(slides, (1600, 900, BLUE))
    assert read_png(picture(client, 1).data)[2] == (0, 0, 255)


# ---------- File picker ----------

def list_files(client, folder, **options):
    return client.get("/presentation/files", query_string={"folder": str(folder)}, headers=AS_STATE, **options)


def test_file_picker_lists_folders_and_pdfs(client, slides, tmp_path):
    (tmp_path / "Sermons").mkdir()
    (tmp_path / "LOUD.PDF").touch()
    (tmp_path / "notes.txt").touch()
    (tmp_path / ".hidden.pdf").touch()
    markup = list_files(client, tmp_path).json["html"]
    assert all(name in markup for name in ("Sermons", "Slides.pdf", "LOUD.PDF", "Up", "Home"))
    assert "notes.txt" not in markup and ".hidden" not in markup


def test_file_picker_with_a_missing_folder(client, tmp_path):
    markup = list_files(client, tmp_path / "gone").json["html"]
    assert "cannot be opened" in markup and "Home" in markup


def test_other_devices_can_present_but_not_look_through_files(client, open_pdf, slides, tmp_path):
    open_pdf(slides)
    options = {"headers": AS_STATE, "environ_overrides": OTHER_DEVICE}
    assert list_files(client, tmp_path, environ_overrides=OTHER_DEVICE).status_code == 403
    assert client.post("/presentation", data={"path": slides}, **options).status_code == 403
    assert 'id="choose-button"' not in client.get("/presentation", environ_overrides=OTHER_DEVICE).text
    assert 'id="choose-button"' in client.get("/presentation").text
    assert client.post("/presentation/next", **options).status_code == 200
    assert client.post("/presentation/reopen", data={"id": load_history()[0]["id"]}, **options).status_code == 200
    assert load_presentation()["page"] == 2


def test_tunnels_and_other_websites_cannot_look_through_files(client, slides, tmp_path):
    assert list_files(client, tmp_path, base_url="http://verses.example.com").status_code == 403
    assert client.get("/presentation/files").status_code == 403
    assert client.post("/presentation", data={"path": slides}).status_code == 403


# ---------- Verses are separate ----------

def test_verses_and_presentations_do_not_affect_each_other(act, client, save, open_pdf, slides):
    before = save()["selection"]
    open_pdf(slides)
    act("/presentation/next")
    assert client.get("/", headers=AS_STATE).json["selection"] == before
    act("/selection/clear")
    act("/history/clear")
    assert load_presentation()["page"] == 2
