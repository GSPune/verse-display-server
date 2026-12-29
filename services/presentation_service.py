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
    presentation = _load()["current"]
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
        presentation = _saved_fields(_check_file(presentation))
        others = [item for item in data["presentations"] if item["id"] != presentation_id]
        _save(presentation, [presentation, *others][:config.PRESENTATION_HISTORY_LIMIT])
        return presentation


def reopen_presentation(presentation_id):
    """Show a PDF from the history again."""
    return open_presentation(find_presentation(presentation_id)["path"])


def find_presentation(presentation_id):
    presentation = _find(_load(), presentation_id)
    if not presentation:
        raise ValueError("That presentation is no longer in the history.")
    return presentation


def clear_presentation():
    """Stop showing the current presentation, keeping it in the history."""
    with _lock:
        _save(None, _load()["presentations"])


def clear_history():
    """Empty the history, leaving the current presentation on screen."""
    with _lock:
        _save(_load()["current"], [])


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
        presentation = _saved_fields({**presentation, "page": page})
        _save(presentation, [
            presentation if item["id"] == presentation["id"] else item
            for item in _load()["presentations"]
        ])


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
    """Look in the history, and at the current presentation, which may have been cleared from it."""
    return next(
        (item for item in (data["current"], *data["presentations"]) if item and item["id"] == presentation_id),
        None,
    )


def _load():
    """Read the saved data, leaving out anything that is damaged."""
    with _lock:
        data = json_file_service.load(config.PRESENTATION_PATH)
    if not isinstance(data, dict):
        data = {}
    saved = data.get("presentations")
    presentations = [item for item in saved if _is_valid(item)] if isinstance(saved, list) else []
    current = data.get("current")
    return {"current": current if _is_valid(current) else None, "presentations": presentations}


def _is_valid(item):
    return (
        isinstance(item, dict)
        and all(isinstance(item.get(key), str) and item[key] for key in ("id", "path", "name"))
        and all(type(item.get(key)) is int and item[key] >= 1 for key in ("page", "page_count"))
    )


def _saved_fields(presentation):
    return {key: presentation[key] for key in ("id", "path", "name", "page", "page_count")}


def _save(current, presentations):
    json_file_service.save(config.PRESENTATION_PATH, {"current": current, "presentations": presentations})
