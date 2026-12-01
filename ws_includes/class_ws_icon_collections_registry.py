"""
Workshop Icon Collections Registry (`ws_includes/class_ws_icon_collections_registry.py`).
Python equivalent of `wp-includes/class-wp-icon-collections-registry.php`.
"""

from typing import Any


class WS_Icon_Collections_Registry:
    """Registry for icon collections available to blocks and admin screens."""

    _instance: "WS_Icon_Collections_Registry | None" = None

    def __init__(self) -> None:
        self.collections: dict[str, dict[str, Any]] = {"core": {"label": "Workshop Core Icons"}}

    @classmethod
    def get_instance(cls) -> "WS_Icon_Collections_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, slug: str, args: dict[str, Any]) -> bool:
        self.collections[slug] = dict(args)
        return True

    def get_all(self) -> dict[str, dict[str, Any]]:
        return dict(self.collections)


WP_Icon_Collections_Registry = WS_Icon_Collections_Registry
