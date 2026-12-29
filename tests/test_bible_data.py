"""The bundled books and Bibles agree with each other."""
import sqlite3
from contextlib import closing

import pytest

import config
from services import verse_service


@pytest.fixture(scope="module")
def books():
    return verse_service.load_books()


def read_verses(language):
    with closing(sqlite3.connect(f"file:{config.BIBLE_DATABASES[language]}?mode=ro", uri=True)) as db:
        return {tuple(row[:3]): row[3] for row in db.execute(
            "SELECT b.name, v.chapter, v.verse, v.text FROM verse v JOIN book b ON b.id = v.book_id")}


def test_there_are_66_books_in_bible_order(books):
    names = [book["english"] for book in books]
    assert len(set(names)) == 66
    assert (names[0], names[38], names[39], names[-1]) == ("Genesis", "Malachi", "Matthew", "Revelation")


def test_every_book_has_a_different_hindi_name(books):
    assert all(book["hindi"].strip() for book in books)
    assert len({book["hindi"] for book in books}) == 66


def test_every_book_has_chapter_and_verse_limits(books):
    assert set(verse_service.verse_limits()) == {book["english"] for book in books}
    assert sum(len(chapters) for chapters in verse_service.verse_limits().values()) == 1189


@pytest.mark.parametrize("book, chapters, chapter, verses", [
    ("Genesis", 50, 1, 31),
    ("Psalms", 150, 119, 176),
    ("Obadiah", 1, 1, 21),
    ("John", 21, 3, 36),
    ("Revelation", 22, 22, 21),
])
def test_known_limits(book, chapters, chapter, verses):
    limits = verse_service.verse_limits()[book]
    assert len(limits) == chapters
    assert limits[chapter - 1] == verses


@pytest.mark.parametrize("language", ["en", "hi"])
def test_every_verse_that_can_be_chosen_has_text(books, language):
    verses = read_verses(language)
    missing = [
        (book["english"], chapter, verse)
        for book in books
        for chapter, last in enumerate(verse_service.verse_limits()[book["english"]], start=1)
        for verse in range(1, last + 1)
        if not (verses.get((book["english"], chapter, verse)) or verses.get((book["hindi"], chapter, verse)))
    ]
    assert missing == []


def test_verse_text_is_in_the_right_language():
    english = verse_service.get_verse_text(config.BIBLE_DATABASES["en"], "John", "यूहन्ना", "3", 16)
    hindi = verse_service.get_verse_text(config.BIBLE_DATABASES["hi"], "John", "यूहन्ना", "3", 16)
    assert "loved the world" in english
    assert "अनन्त जीवन" in hindi


def test_a_verse_that_does_not_exist_has_no_text():
    assert verse_service.get_verse_text(config.BIBLE_DATABASES["en"], "John", "यूहन्ना", "3", 99) is None
