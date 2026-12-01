"""
Workshop Block Pattern Categories Registry (`ws_includes/class_ws_block_pattern_categories_registry.py`).
Python equivalent of `wp-includes/class-wp-block-pattern-categories-registry.php`.
"""

from typing import Any
from ws_includes.block_patterns import _registered_pattern_categories


class WS_Block_Pattern_Categories_Registry:
    """Registry for block pattern categories."""

    _instance: "WS_Block_Pattern_Categories_Registry | None" = None

    @classmethod
    def get_instance(cls) -> "WS_Block_Pattern_Categories_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, category_name: str, category_properties: dict[str, Any]) -> bool:
        _registered_pattern_categories[category_name] = dict(category_properties)
        return True

    def unregister(self, category_name: str) -> bool:
        return bool(_registered_pattern_categories.pop(category_name, None))

    def get_all_registered(self) -> list[dict[str, Any]]:
        return [{"name": k, **v} for k, v in _registered_pattern_categories.items()]


WP_Block_Pattern_Categories_Registry = WS_Block_Pattern_Categories_Registry
