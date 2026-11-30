"""Workshop Network Admin Screen (`ws_admin/network/site_info.py`)."""

from typing import Any
from ws_admin.network.admin import handle_network_request


def run_network_screen(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    return handle_network_request("site-info", current_user)
