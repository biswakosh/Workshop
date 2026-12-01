"""
Workshop Icons Registry (`ws_includes/class_ws_icons_registry.py`).
Python equivalent of `wp-includes/class-wp-icons-registry.php`.
"""

from typing import Any


class WS_Icons_Registry:
    """Registry for individual named SVG icons."""

    _instance: "WS_Icons_Registry | None" = None

    def __init__(self) -> None:
        self.icons: dict[str, dict[str, Any]] = {}

    @classmethod
    def get_instance(cls) -> "WS_Icons_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, name: str, args: dict[str, Any]) -> bool:
        self.icons[name] = dict(args)
        return True

    def get_registered(self, name: str) -> dict[str, Any] | None:
        return self.icons.get(name)

    def get_all_registered(self) -> dict[str, dict[str, Any]]:
        return dict(self.icons)


WP_Icons_Registry = WS_Icons_Registry
