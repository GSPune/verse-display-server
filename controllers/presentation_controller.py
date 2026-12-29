"""The verse pages shown on a projector or TV."""
from flask import jsonify, render_template

import config
from controllers.application_controller import wants_state
from services import selection_service, verse_service


def display():
    return _render("display.html", selection=selection_service.load_selection())


def expanded():
    selection = selection_service.load_selection()
    return _render(
        "expanded.html",
        selection=selection,
        expanded_verse=verse_service.get_expanded_verse(selection),
    )


def _render(template, **content):
    """Render a whole page, or only its partial for a page that is already open."""
    if wants_state():
        return jsonify(html=render_template(f"partials/{template}", **content))
    return render_template(template, websocket_port=config.WEBSOCKET_PORT, **content)
