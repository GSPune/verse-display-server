"""The control page."""
from controllers.application_controller import render_control_page


def index():
    return render_control_page()
