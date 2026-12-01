"""
Workshop Block Styles Registry (`ws_includes/class_ws_block_styles_registry.py`).
Python equivalent of `wp-includes/class-wp-block-styles-registry.php`.
"""

from typing import Any


class WS_Block_Styles_Registry:
    """Registry for per-block style variations."""

    _instance: "WS_Block_Styles_Registry | None" = None

    def __init__(self) -> None:
        self.registered_block_styles: dict[str, dict[str, dict[str, Any]]] = {}

    @classmethod
    def get_instance(cls) -> "WS_Block_Styles_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, block_name: str, style_properties: dict[str, Any]) -> bool:
        name = str(style_properties.get("name", ""))
        if not name:
            return False
        self.registered_block_styles.setdefault(block_name, {})[name] = dict(style_properties)
        return True

    def unregister(self, block_name: str, style_name: str) -> bool:
        return bool(self.registered_block_styles.get(block_name, {}).pop(style_name, None))

    def get_registered_styles_for_block(self, block_name: str) -> dict[str, dict[str, Any]]:
        return dict(self.registered_block_styles.get(block_name, {}))


WP_Block_Styles_Registry = WS_Block_Styles_Registry
