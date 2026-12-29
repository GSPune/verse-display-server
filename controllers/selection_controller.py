"""Changes to the current selection."""
from flask import request

from controllers.application_controller import perform_change
from services import selection_service


def create():
    def change():
        selection = selection_service.create_selection(
            request.form.get("book"),
            request.form.get("chapter"),
            request.form.get("verses", ""),
        )
        return "✅ Saved: {book_en} | {book_hi} {chapter}:{verses}".format(**selection)

    return perform_change(change)


def clear():
    def change():
        selection_service.clear_selection()
        return "🧹 Cleared current selection."

    return perform_change(change)


def previous_verse():
    return perform_change(selection_service.previous_verse)


def next_verse():
    return perform_change(selection_service.next_verse)


def select_verse():
    return perform_change(lambda: selection_service.select_verse(
        request.form.get("verse", ""),
        request.form.get("verse_index", type=int),
    ))
