"""Changes to the history."""
from controllers.application_controller import perform_change
from services import history_service


def clear():
    def change():
        history_service.clear_history()
        return "🧹 Cleared history."

    return perform_change(change)
