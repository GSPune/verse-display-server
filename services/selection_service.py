"""The current selection, and which of its verses is showing.

Input that cannot be used raises a ValueError with a message for the person using the page.
"""
import config
from services import history_service, json_file_service, verse_service


def load_selection():
    return json_file_service.load(config.CACHE_PATH)


def save_selection(selection):
    json_file_service.save(config.CACHE_PATH, selection)


def clear_selection():
    json_file_service.delete(config.CACHE_PATH)


def create_selection(book_en, chapter, verses):
    """Check and save a new selection, and add it to the history."""
    book_hi = next(
        (book["hindi"] for book in verse_service.load_books() if book["english"] == book_en),
        None,
    )
    if not book_hi:
        raise ValueError("Please choose a book.")

    limits = verse_service.verse_limits()[book_en]
    if chapter not in map(str, range(1, len(limits) + 1)):
        raise ValueError(f"Choose a chapter from 1 to {len(limits)} for {book_en}.")

    # Cap both ends before expanding ranges, even for direct form submissions.
    verses = verse_service.cap_verses(verses, limits[int(chapter) - 1])

    selection = {
        "book_en": book_en,
        "book_hi": book_hi,
        "chapter": chapter,
        "verses": verses,
        "verse_array": verse_service.expand_verses(verses),
        "verse_array_index": 0,
    }
    save_selection(selection)
    history_service.add_to_history(selection)
    return selection


def previous_verse():
    """Move to the previous verse, stopping at the first."""
    _step(-1)


def next_verse():
    """Move to the next verse, stopping at the last."""
    _step(1)


def _step(change):
    selection = load_selection()
    if not selection.get("verse_array"):
        return

    last_index = len(selection["verse_array"]) - 1
    index = selection.get("verse_array_index", 0) + change
    selection["verse_array_index"] = max(0, min(last_index, index))
    save_selection(selection)


def select_verse(verse, index=None):
    """Jump directly to a verse of the selection."""
    selection = load_selection()
    if not selection.get("verse_array"):
        raise ValueError("No verse selection available.")

    verse = verse.strip()
    if not verse:
        raise ValueError("Please select a verse.")

    matches = [i for i, item in enumerate(selection["verse_array"]) if str(item) == verse]
    if not matches:
        raise ValueError(f"Verse {verse} is not in the current selection.")

    # A verse can be listed more than once, so prefer the place that was chosen.
    selection["verse_array_index"] = index if index in matches else matches[0]
    save_selection(selection)
