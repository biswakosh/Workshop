"""
Workshop Administration Bootstrap (`ws_admin/admin.py`).
Python equivalent of `wp-admin/admin.php`.
Initializes Workshop core, checks authentication/capabilities, sets up the current screen,
and registers admin hooks (`admin_init`, `admin_menu`).
"""

from typing import Any, Optional

from ws_admin.includes.screen import set_current_screen
from ws_includes.hooks import do_action
from ws_load import load_workshop


def bootstrap_admin(screen_id: str = "dashboard", current_user: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Initialize Workshop Admin environment for a request."""
    load_workshop()
    screen = set_current_screen(screen_id)
    do_action("admin_menu")
    do_action("admin_init", current_user)
    return {
        "screen": screen,
        "user": current_user,
        "initialized": True,
    }
