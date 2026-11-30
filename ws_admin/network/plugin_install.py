"""Workshop Network Admin Screen (`ws_admin/network/plugin_install.py`)."""

from typing import Any
from ws_admin.network.admin import handle_network_request


def run_network_screen(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    return handle_network_request("plugin-install", current_user)
