"""
Workshop Block Patterns Registry (`ws_includes/class_ws_block_patterns_registry.py`).
Python equivalent of `wp-includes/class-wp-block-patterns-registry.php`.
"""

from typing import Any
from ws_includes.block_patterns import (
    _registered_patterns,
    get_all_registered_block_patterns,
    register_block_pattern,
    unregister_block_pattern,
)


class WS_Block_Patterns_Registry:
    """Registry for block patterns."""

    _instance: "WS_Block_Patterns_Registry | None" = None

    @classmethod
    def get_instance(cls) -> "WS_Block_Patterns_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, pattern_name: str, pattern_properties: dict[str, Any]) -> bool:
        register_block_pattern(pattern_name, pattern_properties)
        return True

    def unregister(self, pattern_name: str) -> bool:
        unregister_block_pattern(pattern_name)
        return True

    def get_registered(self, pattern_name: str) -> dict[str, Any] | None:
        return _registered_patterns.get(pattern_name)

    def get_all_registered(self) -> list[dict[str, Any]]:
        return get_all_registered_block_patterns()


WP_Block_Patterns_Registry = WS_Block_Patterns_Registry
