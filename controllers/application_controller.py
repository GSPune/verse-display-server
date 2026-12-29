"""Shared by the controllers."""
from flask import current_app, g, jsonify, render_template, request

import config
from services import history_service, live_update_service, selection_service, verse_service


def wants_state():
    """True when an open page asks for its live content rather than a full page."""
    return request.headers.get("X-Requested-With") == "fetch"


def render_control_page(message=None, error=False):
    """Render the control page, or only the parts of it that change."""
    selection = selection_service.load_selection()
    history = history_service.load_history()

    if wants_state():
        live = {"selection": selection, "history": history}
        return jsonify(
            selection=selection or None,
            message=message,
            error=error,
            panels={
                "current": render_template("partials/current.html", **live),
                "expanded": render_template("partials/expanded_controls.html", **live),
                "history": render_template("partials/history.html", **live),
            },
        )

    limits = verse_service.verse_limits()
    return render_template(
        "index.html",
        books=verse_service.load_books(),
        verse_limits=limits,
        max_chapters=max(map(len, limits.values())),
        selection=selection,
        message=message,
        error=error,
        websocket_port=config.WEBSOCKET_PORT,
        history=history,
    )


def perform_change(change, subject="selection", load=selection_service.load_selection,
                   render=render_control_page):
    """Run a change, tell every open page about it, and answer with the page that made it.

    The change returns a message to show, or None. A ValueError means it was rejected.
    """
    action = request.endpoint
    try:
        message = change()
    except ValueError as e:
        current_app.logger.warning("[request:%s] Action %r rejected: %s", g.request_id, action, e)
        return render(f"⚠️ {e}", error=True)

    current_app.logger.info(
        "[request:%s] Action %r succeeded; %s=%s",
        g.request_id,
        action,
        subject,
        load(),
    )
    live_update_service.notify_update(subject, request.headers.get("X-Client-Id"))
    return render(message)
