"""Workshop User Dashboard Screen (`ws_admin/user/user_edit.py`)."""

from typing import Any
from ws_admin.user.admin import handle_user_admin_request


def run_user_screen(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    return handle_user_admin_request("user-edit", current_user)
