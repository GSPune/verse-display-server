"""Every address in the app, and the controller action that answers it."""
from controllers import (
    control_controller,
    history_controller,
    presentation_controller,
    presentation_display_controller,
    presentation_master_controller,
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

    ("GET", "/presentation", "presentation_master", presentation_master_controller.index),
    ("GET", "/presentation/files", "presentation_files", presentation_master_controller.files),
    ("POST", "/presentation", "open_presentation", presentation_master_controller.create),
    ("POST", "/presentation/reopen", "reopen_presentation", presentation_master_controller.reopen),
    ("POST", "/presentation/previous", "previous_page", presentation_master_controller.previous_page),
    ("POST", "/presentation/next", "next_page", presentation_master_controller.next_page),
    ("POST", "/presentation/clear", "clear_presentation", presentation_master_controller.clear),
    ("POST", "/presentation/history/clear", "clear_presentation_history",
     presentation_master_controller.clear_history),

    ("GET", "/presentation/display", "presentation_display", presentation_display_controller.display),
    ("GET", "/presentation/<presentation_id>/pages/<int:page>", "presentation_page",
     presentation_display_controller.page_image),
]


def register_routes(app):
    for method, address, name, action in ROUTES:
        app.add_url_rule(address, name, action, methods=[method])
