"""Workshop User Dashboard Screen (`ws_admin/user/about.py`)."""

from typing import Any
from ws_admin.user.admin import handle_user_admin_request


def run_user_screen(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    return handle_user_admin_request("about", current_user)
