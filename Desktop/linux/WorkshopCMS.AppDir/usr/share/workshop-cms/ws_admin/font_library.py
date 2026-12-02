"""
Workshop Font Library Administration Screen (`ws_admin/font_library.py`).
Python equivalent of `wp-admin/font-library.php`.
"""

from typing import Any
from ws_admin.admin import bootstrap_admin
from ws_admin.views import handle_admin_request


SCREEN_ROUTE = "/ws-admin/font-library"


def run_screen(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, dict[str, Any]],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    bootstrap_admin(SCREEN_ROUTE, current_user)
    return handle_admin_request(method, SCREEN_ROUTE, query, form, files, current_user)
