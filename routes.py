"""Every address in the app, and the controller action that answers it."""
from controllers import (
    control_controller,
    history_controller,
    presentation_controller,
    selection_controller,
)

# Method, address, name for url_for(), action
ROUTES = [
    ("GET", "/", "control", control_controller.index),
    ("GET", "/display", "display", presentation_controller.display),
    ("GET", "/expanded", "expanded", presentation_controller.expanded),

    ("POST", "/selection", "save_selection", selection_controller.create),
    ("POST", "/selection/clear", "clear_selection", selection_controller.clear),
    ("POST", "/selection/previous", "previous_verse", selection_controller.previous_verse),
    ("POST", "/selection/next", "next_verse", selection_controller.next_verse),
    ("POST", "/selection/verse", "select_verse", selection_controller.select_verse),

    ("POST", "/history/clear", "clear_history", history_controller.clear),
]


def register_routes(app):
    for method, address, name, action in ROUTES:
        app.add_url_rule(address, name, action, methods=[method])
