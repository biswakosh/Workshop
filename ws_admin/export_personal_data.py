"""Workshop Admin Screen Module (`ws_admin/export_personal_data.py`)."""

from typing import Any
from ws_admin.admin import bootstrap_admin
from ws_admin.views import handle_admin_request


SCREEN_ROUTE = "/ws-admin/export-personal-data"


def run_screen(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, dict[str, Any]],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    bootstrap_admin(SCREEN_ROUTE, current_user)
    return handle_admin_request(method, SCREEN_ROUTE, query, form, files, current_user)
