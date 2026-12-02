"""Workshop Admin Filters (`ws_admin/includes/admin_filters.py`)."""
from ws_includes.hooks import add_action, add_filter


def add_admin_filters() -> None:
    add_action("admin_init", lambda: None)


add_admin_filters()
