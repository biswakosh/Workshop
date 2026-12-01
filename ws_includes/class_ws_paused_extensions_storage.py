"""
Workshop Paused Extensions Storage (`ws_includes/class_ws_paused_extensions_storage.py`).
Python equivalent of `wp-includes/class-wp-paused-extensions-storage.php`.
"""

from typing import Any
from ws_includes.db import get_option, update_option


class WS_Paused_Extensions_Storage:
    """Stores plugins or themes paused due to fatal runtime errors."""

    def __init__(self, extension_type: str = "plugin") -> None:
        self.type = extension_type
        self.option_name = f"ws_paused_{extension_type}s"

    def set(self, extension: str, error: dict[str, Any]) -> bool:
        data = get_option(self.option_name, {})
        if not isinstance(data, dict):
            data = {}
        data[extension] = dict(error)
        update_option(self.option_name, data)
        return True

    def delete(self, extension: str) -> bool:
        data = get_option(self.option_name, {})
        if isinstance(data, dict) and extension in data:
            del data[extension]
            update_option(self.option_name, data)
            return True
        return False

    def get_all(self) -> dict[str, Any]:
        data = get_option(self.option_name, {})
        return data if isinstance(data, dict) else {}


WP_Paused_Extensions_Storage = WS_Paused_Extensions_Storage
