"""
Workshop Block Supports Registry (`ws_includes/class_ws_block_supports.py`).
Python equivalent of `wp-includes/class-wp-block-supports.php`.
"""

from typing import Any
from ws_includes.block_supports import apply_block_supports


class WS_Block_Supports:
    """Manages registered block support attributes and CSS class generation."""

    _instance: "WS_Block_Supports | None" = None

    def __init__(self) -> None:
        self.block_supports: dict[str, dict[str, Any]] = {}

    @classmethod
    def get_instance(cls) -> "WS_Block_Supports":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, name: str, config: dict[str, Any]) -> None:
        self.block_supports[name] = dict(config)

    def apply_block_supports(self, block_type: dict[str, Any] | None = None, block_attrs: dict[str, Any] | None = None) -> dict[str, str]:
        return apply_block_supports(block_attrs or {})


WP_Block_Supports = WS_Block_Supports
