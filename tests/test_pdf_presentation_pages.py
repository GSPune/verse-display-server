"""The Presentation Master and Presentation Display in a real browser."""
import base64
import json

import pytest
from playwright.sync_api import expect
from websockets.sync.client import connect

from helpers import make_pdf, wait_until
from test_presentation import SCREEN, assert_box, move, resize

pytestmark = pytest.mark.browser

PAGES = [(1600, 900, "1 0 0"), (600, 800, "0 1 0"), (1600, 900, "0 0 1")]
RED, GREEN, BLUE = [255, 0, 0], [0, 255, 0], [0, 0, 255]

# The part of the screen the page covers, and its colour, read from the picture itself.
SHOWN_PAGE = """() => {
  const picture = document.querySelector('#presentation-content img');
  if (!picture?.naturalWidth) return null;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const context = canvas.getContext('2d');
  context.drawImage(picture, 0, 0, 1, 1);
  return {
    colour: [...context.getImageData(0, 0, 1, 1).data].slice(0, 3),
    size: Math.max(picture.naturalWidth, picture.naturalHeight),
    ratio: picture.naturalWidth / picture.naturalHeight,
    fit: getComputedStyle(picture).objectFit + ' ' + getComputedStyle(picture).objectPosition,
  };
}"""


@pytest.fixture
def slides(tmp_path):
    return make_pdf(tmp_path / "Slides.pdf", *PAGES)


@pytest.fixture
def master(new_page, server):
    return lambda **options: new_page(server.url + "/presentation", **options)


@pytest.fixture
def display(new_page, server):
    def open_display(**options):
        page = new_page(server.url + "/presentation/display", **{"viewport": SCREEN, **options})
        return page, page.locator("#presentation-content")
    return open_display


def expect_page(page, colour):
    page.wait_for_function(f"colour => ({SHOWN_PAGE})()?.colour.join() === colour.join()", arg=colour, timeout=15000)


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def test_the_whole_workflow(master, display, server, slides, tmp_path):
    (tmp_path / "Sunday").mkdir()
    make_pdf(tmp_path / "Sunday" / "Other.pdf", (600, 800, "0 0 1"))
    control = master()
    screen, panel = display()
    screen.evaluate("window.notReloaded = true")
    expect(panel).to_be_hidden()

    # The picker starts in the home folder, so send it to the test's folder first.
    button(control, "Choose PDF").click()
    expect(control.locator("#file-dialog")).to_be_visible()
    control.evaluate("folder => openFolder(folder)", str(tmp_path))
    button(control, "Sunday").click()
    expect(control.locator("#folder-path")).to_contain_text("Sunday")
    button(control, "↑ Up").click()
    button(control, "Slides.pdf").click()
    expect(control.locator("#file-dialog")).to_be_hidden()
    expect(control.locator("#message")).to_have_text("✅ Opened: Slides.pdf")
    expect(control.locator("#history-panel")).to_contain_text("Slides.pdf")
    expect(control.locator("#page-count")).to_have_text("of 3")
    expect(button(control, "Previous page")).to_be_disabled()
    expect_page(screen, RED)

    button(control, "Next page").click()
    expect(control.locator("#current-page-value")).to_have_text("2")
    control.wait_for_function("document.getElementById('page-preview').naturalHeight === 1280")
    expect_page(screen, GREEN)
    button(control, "Next page").click()
    expect(button(control, "Next page")).to_be_disabled()
    expect_page(screen, BLUE)
    button(control, "Previous page").click()
    expect_page(screen, GREEN)
    assert screen.evaluate("window.notReloaded")

    saved = json.loads((server.folder / "presentation_data.json").read_text(encoding="utf-8"))
    assert (saved["presentations"][0]["path"], saved["presentations"][0]["page"]) == (slides, 2)


def test_history_reopens_at_the_last_page(master, display, server, slides, tmp_path):
    server.post("/presentation", path=slides)
    server.post("/presentation/next")
    server.post("/presentation", path=make_pdf(tmp_path / "Other.pdf", (600, 800, "0 0 1")))
    control = master()
    screen, _ = display()
    expect_page(screen, BLUE)
    control.locator("#history-panel").get_by_role("button", name="Slides.pdf").click()
    expect(control.locator("#current-page-value")).to_have_text("2")
    expect(control.locator("#history-panel li")).to_have_count(2)
    expect_page(screen, GREEN)


def test_clear_buttons(master, display, server, slides):
    server.post("/presentation", path=slides)
    control = master()
    screen, panel = display()
    expect_page(screen, RED)
    button(control, "Clear History").click()
    expect(control.locator("#history-panel")).to_contain_text("Opened presentations will appear here.")
    expect(panel).to_be_visible()
    button(control, "Clear Presentation").click()
    expect(control.locator("#message")).to_have_text("🧹 Cleared current presentation.")
    expect(control.locator("#current-panel")).to_be_empty()
    expect(panel).to_be_hidden()
    server.post("/presentation", path=slides)
    expect_page(screen, RED)
    expect(panel).to_be_visible()


def test_links_between_the_pages(new_page, server):
    control = new_page(server.url)
    with control.expect_popup() as popup:
        control.get_by_role("link", name="Presentation Master").click()
    expect(popup.value.get_by_role("link", name="View Presentation")).to_be_visible()
    expect(popup.value.get_by_role("link", name="View Verse")).to_have_count(0)
    with popup.value.expect_popup() as verses:
        popup.value.get_by_role("link", name="Verse Master").click()
    expect(verses.value.get_by_role("heading", name="Select Verse")).to_be_visible()


def test_quick_clicks_all_count(master, display, server, tmp_path):
    server.post("/presentation", path=make_pdf(tmp_path / "Long.pdf", *[(1600, 900, "1 0 0")] * 7, (1600, 900, "0 0 1")))
    control = master()
    screen, _ = display()
    expect_page(screen, RED)
    control.evaluate("for (let i = 0; i < 7; i += 1) document.getElementById('next-button').click()")
    expect(control.locator("#current-page-value")).to_have_text("8")
    expect_page(screen, BLUE)


def test_masters_stay_in_sync(master, server, slides):
    server.post("/presentation", path=slides)
    first, second = master(), master()
    button(first, "Next page").click()
    expect(second.locator("#current-page-value")).to_have_text("2")


def test_a_missing_file_is_explained(master, display, server, slides, tmp_path):
    server.post("/presentation", path=slides)
    control = master()
    screen, panel = display()
    expect_page(screen, RED)
    (tmp_path / "Slides.pdf").unlink()
    button(control, "Next page").click()
    expect(control.locator("#message")).to_contain_text("cannot be found")
    expect(button(control, "Next page")).to_be_disabled()


def test_the_picker_reports_a_file_it_cannot_open(master, tmp_path):
    (tmp_path / "Broken.pdf").write_text("nothing useful")
    control = master()
    control.evaluate("folder => openFolder(folder)", str(tmp_path))
    button(control, "Broken.pdf").click()
    expect(control.locator("#message")).to_contain_text("Broken.pdf cannot be opened")


@pytest.mark.parametrize("width", [320, 768, 1280, 1920])
def test_master_never_scrolls_sideways(master, server, tmp_path, width):
    server.post("/presentation", path=make_pdf(tmp_path / f"{'Long_name' * 12}.pdf", *PAGES))
    control = master(viewport={"width": width, "height": 800})
    expect(control.locator("#page-preview")).to_be_visible()
    assert control.evaluate("document.documentElement.scrollWidth") <= width


# ---------- Presentation Display ----------

def test_resizing_never_distorts_the_page(display, server, slides):
    server.post("/presentation", path=slides)
    screen, panel = display()
    picture = panel.locator("img")
    for page, ratio in ((1, 1600 / 900), (2, 600 / 800)):
        if page == 2:
            server.post("/presentation/next")
            expect_page(screen, GREEN)
        for by in ((-500, 0), (300, -300), (-200, 100)):
            resize(screen, panel, "se", by)
            shown = screen.evaluate(SHOWN_PAGE)
            assert shown["ratio"] == pytest.approx(ratio, rel=0.005)
            assert shown["fit"] == "contain 50% 50%"
            outer, inner = panel.bounding_box(), picture.bounding_box()
            assert (inner["width"], inner["height"]) == pytest.approx((outer["width"] - 4, outer["height"] - 4), abs=1)


def test_centred_in_a_panel_of_another_shape(display, server, slides):
    """Look at the screen itself: a wide page in a square panel leaves equal bands above and below."""
    server.post("/presentation", path=slides)
    screen, panel = display()
    expect_page(screen, RED)
    resize(screen, panel, "se", (-(SCREEN["width"] - 604), -(SCREEN["height"] - 604)))
    assert_box(panel, x=0, y=0, width=604, height=604)
    # The page is 600 x 337.5, so it covers 133 to 471 of 604.
    image = screen.screenshot()
    colours = screen.evaluate("""async (data) => {
      const image = new Image();
      image.src = `data:image/png;base64,${data}`;
      await image.decode();
      const canvas = document.createElement('canvas');
      canvas.width = image.width; canvas.height = image.height;
      const context = canvas.getContext('2d');
      context.drawImage(image, 0, 0);
      return [[302, 125], [302, 141], [302, 463], [302, 479], [10, 302], [594, 302]]
        .map(([x, y]) => context.getImageData(x, y, 1, 1).data[0] > 200);
    }""", base64.b64encode(image).decode())
    assert colours == [False, True, True, False, True, True]


def test_panel_moves_and_is_remembered(display, server, slides):
    server.post("/presentation", path=slides)
    screen, panel = display()
    expect_page(screen, RED)
    resize(screen, panel, "se", (-400, -300))
    move(screen, panel, (100, 80))
    expected = {"x": 100, "y": 80, "width": SCREEN["width"] - 400, "height": SCREEN["height"] - 300}
    assert_box(panel, **expected)
    screen.reload()
    expect_page(screen, RED)
    assert_box(panel, **expected)


def test_fills_the_window_until_it_is_resized(display, server, slides):
    server.post("/presentation", path=slides)
    screen, panel = display(viewport={"width": 800, "height": 500})
    expect_page(screen, RED)
    screen.set_viewport_size({"width": 1700, "height": 900})
    screen.reload()
    assert_box(panel, x=0, y=0, width=1700, height=900)


def test_a_larger_panel_gets_a_sharper_picture(display, server, slides):
    server.post("/presentation", path=slides)
    screen, _ = display(viewport={"width": 600, "height": 400})
    expect_page(screen, RED)
    assert screen.evaluate(SHOWN_PAGE)["size"] == 640
    screen.set_viewport_size({"width": 1700, "height": 900})
    screen.wait_for_function(f"({SHOWN_PAGE})()?.size === 1920")


def test_the_screen_never_goes_blank_between_pages(display, server, slides):
    server.post("/presentation", path=slides)
    screen, _ = display(viewport={"width": 600, "height": 400})
    expect_page(screen, RED)
    screen.evaluate("""() => {
      window.blankFrames = 0;
      const check = () => {
        const picture = document.querySelector('#presentation-content img');
        if (!picture?.complete || !picture.naturalWidth) window.blankFrames += 1;
        requestAnimationFrame(check);
      };
      check();
    }""")
    server.post("/presentation/next")
    expect_page(screen, GREEN)
    screen.set_viewport_size({"width": 1700, "height": 900})
    screen.wait_for_function(f"({SHOWN_PAGE})()?.size === 1920")
    server.post("/presentation/next")
    expect_page(screen, BLUE)
    assert screen.evaluate("window.blankFrames") == 0


def test_page_changes_send_only_page_pictures(display, server, slides):
    server.post("/presentation", path=slides)
    screen, _ = display()
    expect_page(screen, RED)
    requests = []
    screen.on("request", lambda request: requests.append(request.url))
    server.post("/presentation/next")
    expect_page(screen, GREEN)
    assert not [url for url in requests if url.endswith(".pdf") or "/static/" in url]


def test_display_restores_after_a_restart(new_page, own_server, slides):
    own_server.post("/presentation", path=slides)
    screen = new_page(own_server.url + "/presentation/display", viewport=SCREEN)
    expect_page(screen, RED)
    own_server.stop()
    own_server.start()
    own_server.post("/presentation/next")
    expect_page(screen, GREEN)
    assert "Slides.pdf" in own_server.state("/presentation")["panels"]["history"]


# ---------- WebSocket messages ----------

def test_presentation_and_verse_updates_are_separate(server, slides):
    before = server.log().count("[websocket] Connected")
    with connect(f"ws://127.0.0.1:{server.websocket_port}") as socket:
        wait_until(lambda: server.log().count("[websocket] Connected") > before, server.log)
        server.post("/presentation", path=slides, headers={"X-Client-Id": "abc"})
        assert json.loads(socket.recv(timeout=5)) == {"type": "presentation_updated", "source": "abc"}
        server.save("John", "3", "16")
        assert json.loads(socket.recv(timeout=5)) == {"type": "selection_updated", "source": None}


def test_verse_pages_ignore_presentation_updates(new_page, server, slides):
    page = new_page(server.url + "/display", viewport=SCREEN)
    page.wait_for_load_state("networkidle")
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    server.post("/presentation", path=slides)
    server.post("/presentation/next")
    page.wait_for_timeout(400)
    assert requests == []
