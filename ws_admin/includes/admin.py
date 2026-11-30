"""
Workshop Admin Includes Loader (`ws_admin/includes/admin.py`).
Python equivalent of `wp-admin/includes/admin.php`.
Loads core admin helper modules cleanly.
"""

from ws_admin.includes import (
    ajax_actions,
    class_ws_list_table,
    class_ws_screen,
    class_ws_site_health,
    menu,
    meta_boxes,
    schema,
    screen,
    upgrade,
)

__all__ = [
    "ajax_actions",
    "class_ws_list_table",
    "class_ws_screen",
    "class_ws_site_health",
    "menu",
    "meta_boxes",
    "schema",
    "screen",
    "upgrade",
]
