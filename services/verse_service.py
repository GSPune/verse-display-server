"""Bible books, chapter and verse limits, verse input, and verse text."""
import re
import sqlite3
from contextlib import closing
from functools import lru_cache

import config
from services import json_file_service


def load_books():
    """Load 66 Bible books from JSON."""
    return json_file_service.load(config.BOOKS_PATH)


def _open_bible(database):
    return closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True))


@lru_cache(maxsize=1)
def verse_limits():
    """Cache each book's verse maxima in chapter order."""
    limits = {}
    with _open_bible(config.BIBLE_DATABASES["en"]) as db:
        for book, maximum in db.execute("""
            SELECT b.name, MAX(v.verse)
            FROM book b JOIN verse v ON v.book_id = b.id
            GROUP BY b.name, v.chapter ORDER BY b.name, v.chapter
        """):
            limits.setdefault(book, []).append(maximum)
    return limits


def cap_verses(verses, maximum):
    """Check verse input and lower numbers past the end of the chapter to its last verse."""
    if not verses.strip():
        raise ValueError("Please enter a verse.")

    for chunk in verses.split(","):
        if not re.fullmatch(r"\s*\d+\s*(-\s*\d+\s*)?", chunk):
            raise ValueError("Enter verses like 1, 2-5, 10.")

    def cap_verse(match):
        number = int(match.group())
        if number < 1:
            raise ValueError("Verse numbers start at 1.")
        return str(min(number, maximum))

    return re.sub(r"\d+", cap_verse, verses)


def expand_verses(verses):
    """Turn checked verse input such as "1, 3-5" into a list of verse numbers."""
    def expand_chunk(chunk):
        parts = chunk.strip().split("-")

        if len(parts) == 1:
            return [int(parts[0])]

        start, end = map(int, parts)

        if start > end:
            raise ValueError(f"Invalid verse range: {chunk}")

        return list(range(start, end + 1))

    return [verse for chunk in verses.split(",") for verse in expand_chunk(chunk)]


def get_verse_text(database, book_en, book_hi, chapter, verse):
    """Fetch a verse from a Bible SQLite database."""
    with _open_bible(database) as db:
        result = db.execute(
            """
            SELECT v.text
            FROM verse v
            JOIN book b ON b.id = v.book_id
            WHERE b.name IN (?, ?)
              AND v.chapter = ?
              AND v.verse = ?
            LIMIT 1
            """,
            (book_en, book_hi, chapter, verse),
        ).fetchone()
    return result[0] if result else None


def get_expanded_verse(selection):
    """Fetch the current verse in both English and Hindi, if there is one."""
    if not selection or not selection.get("verse_array"):
        return None

    verse = selection["verse_array"][selection["verse_array_index"]]

    def text(language):
        return get_verse_text(
            config.BIBLE_DATABASES[language],
            selection["book_en"],
            selection["book_hi"],
            selection["chapter"],
            verse,
        )

    return {"english": text("en"), "hindi": text("hi"), "reference": verse}
