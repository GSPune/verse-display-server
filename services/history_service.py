"""Recently saved selections, newest first."""
import config
from services import json_file_service

# What makes two selections the same, whichever verse is currently shown.
IDENTITY = ("book_en", "book_hi", "chapter", "verses")


def load_history():
    return json_file_service.load(config.HISTORY_PATH)


def add_to_history(selection):
    """Put a selection at the top, moving it there if it is already listed."""
    history = load_history()
    others = [
        item for item in history.get("verses", [])
        if any(item[key] != selection[key] for key in IDENTITY)
    ]
    history["verses"] = [selection, *others][:config.HISTORY_LIMIT]
    json_file_service.save(config.HISTORY_PATH, history)


def clear_history():
    json_file_service.delete(config.HISTORY_PATH)
