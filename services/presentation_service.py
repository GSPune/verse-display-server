"""The PDF being presented, its current page, and recently opened PDFs.

Input that cannot be used raises a ValueError with a message for the person using the page.
"""
import hashlib
import os
import threading

import config
from services import json_file_service, pdf_service

# Requests run in parallel; this keeps one from reading the file while another writes it.
_lock = threading.RLock()


def load_history():
    """Return the opened presentations, newest first."""
    return _load()["presentations"]


def load_presentation():
    """Return the current presentation as it can be shown now, or an empty dict.

    "problem" explains why its file cannot be shown, if that is the case.
    """
    data = _load()
    presentation = _find(data, data["current"])
    if not presentation:
        return {}
    try:
        return {**_check_file(presentation), "problem": None}
    except ValueError as e:
        return {**presentation, "version": None, "problem": str(e)}


def open_presentation(path):
    """Show a PDF at the page it was last on, and put it at the top of the history."""
    if not path or not os.path.isabs(path):
        raise ValueError("Please choose a PDF.")

    # One file is one entry, however it was reached.
    path = os.path.realpath(path)
    presentation_id = hashlib.sha256(os.path.normcase(path).encode()).hexdigest()[:16]
    with _lock:
        data = _load()
        presentation = _find(data, presentation_id) or {
            "id": presentation_id,
            "path": path,
            "name": os.path.basename(path),
            "page": 1,
            "page_count": 1,
        }
        return _save(data, _check_file(presentation))


def reopen_presentation(presentation_id):
    """Show a PDF from the history again."""
    return open_presentation(find_presentation(presentation_id)["path"])


def find_presentation(presentation_id):
    presentation = _find(_load(), presentation_id)
    if not presentation:
        raise ValueError("That presentation is no longer in the history.")
    return presentation


def previous_page():
    """Move to the previous page, stopping at the first."""
    _step(-1)


def next_page():
    """Move to the next page, stopping at the last."""
    _step(1)


def _step(change):
    with _lock:
        presentation = load_presentation()
        if not presentation:
            raise ValueError("Please choose a PDF.")
        if presentation["problem"]:
            raise ValueError(presentation["problem"])

        page = max(1, min(presentation["page_count"], presentation["page"] + change))
        _save(_load(), {**presentation, "page": page})


def _check_file(presentation):
    """Add the file's version and page count, and keep the page within it."""
    page_count = pdf_service.page_count(presentation["path"])
    return {
        **presentation,
        "page": min(presentation["page"], page_count),
        "page_count": page_count,
        "version": pdf_service.file_version(presentation["path"]),
    }


def _find(data, presentation_id):
    return next((item for item in data["presentations"] if item["id"] == presentation_id), None)


def _load():
    """Read the saved data, leaving out anything that is damaged."""
    with _lock:
        data = json_file_service.load(config.PRESENTATION_PATH)
    if not isinstance(data, dict):
        data = {}
    saved = data.get("presentations")
    presentations = [item for item in saved if _is_valid(item)] if isinstance(saved, list) else []
    return {"current": data.get("current"), "presentations": presentations}


def _is_valid(item):
    return (
        isinstance(item, dict)
        and all(isinstance(item.get(key), str) and item[key] for key in ("id", "path", "name"))
        and all(type(item.get(key)) is int and item[key] >= 1 for key in ("page", "page_count"))
    )


def _save(data, presentation):
    """Save a presentation as the current one, at the top of the history."""
    saved = {key: presentation[key] for key in ("id", "path", "name", "page", "page_count")}
    others = [item for item in data["presentations"] if item["id"] != saved["id"]]
    json_file_service.save(config.PRESENTATION_PATH, {
        "current": saved["id"],
        "presentations": [saved, *others][:config.PRESENTATION_HISTORY_LIMIT],
    })
    return saved
