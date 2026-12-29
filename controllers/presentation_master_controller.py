"""The page that chooses a PDF and steps through it."""
import os
from urllib.parse import urlsplit

from flask import abort, jsonify, render_template, request

import config
from controllers import application_controller
from controllers.application_controller import wants_state
from services import file_browser_service, presentation_service


def index():
    return _render_master_page()


def files():
    """List a folder for the file picker."""
    _require_this_computer()
    folder = request.args.get("folder")
    presentation = presentation_service.load_presentation()
    if not folder and presentation and not presentation["problem"]:
        folder = os.path.dirname(presentation["path"])
    try:
        listing, problem = file_browser_service.list_folder(folder), None
    except ValueError as e:
        # Start again from the home folder.
        listing, problem = file_browser_service.list_folder(), str(e)
    return jsonify(html=render_template("partials/presentation_files.html", listing=listing, problem=problem))


def create():
    _require_this_computer()
    return _perform_change(lambda: _opened(presentation_service.open_presentation(request.form.get("path", ""))))


def reopen():
    return _perform_change(lambda: _opened(presentation_service.reopen_presentation(request.form.get("id", ""))))


def previous_page():
    return _perform_change(presentation_service.previous_page)


def next_page():
    return _perform_change(presentation_service.next_page)


def clear():
    def change():
        presentation_service.clear_presentation()
        return "🧹 Cleared current presentation."

    return _perform_change(change)


def clear_history():
    def change():
        presentation_service.clear_history()
        return "🧹 Cleared history."

    return _perform_change(change)


def _opened(presentation):
    return "✅ Opened: {name}".format(**presentation)


def _perform_change(change):
    return application_controller.perform_change(
        change,
        subject="presentation",
        load=presentation_service.load_presentation,
        render=_render_master_page,
    )


def _is_this_computer():
    """True when the page is open on the computer that runs the server.

    The app has no sign-in, so other devices must not be able to look through its files.
    The address is checked too, because a tunnel or proxy also connects from this computer.
    """
    local = ("localhost", "127.0.0.1", "::1")
    return request.remote_addr in local and urlsplit(f"//{request.host}").hostname in local


def _require_this_computer():
    # Other websites cannot send the header that wants_state() looks for.
    if not (_is_this_computer() and wants_state()):
        abort(403)


def _render_master_page(message=None, error=False):
    """Render the whole page, or only the parts of it that change."""
    live = {
        "presentation": presentation_service.load_presentation(),
        "history": presentation_service.load_history(),
    }
    if wants_state():
        return jsonify(
            message=message,
            error=error,
            panels={
                "current": render_template("partials/presentation_controls.html", **live),
                "history": render_template("partials/presentation_history.html", **live),
            },
        )
    return render_template(
        "presentation_master.html",
        can_choose_files=_is_this_computer(),
        message=message,
        error=error,
        websocket_port=config.WEBSOCKET_PORT,
        **live,
    )
