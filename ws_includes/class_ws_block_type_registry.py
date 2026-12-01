"""
Workshop Block Type Registry (`ws_includes/class_ws_block_type_registry.py`).
Python equivalent of `wp-includes/class-wp-block-type-registry.php`.
"""

from typing import Any
from ws_includes.blocks import _registered_blocks
from ws_includes.class_ws_block_type import WS_Block_Type


class WS_Block_Type_Registry:
    """Singleton registry for all registered block types."""

    _instance: "WS_Block_Type_Registry | None" = None

    def __init__(self) -> None:
        self.registered_block_types: dict[str, WS_Block_Type] = {
            k: WS_Block_Type(k, v) for k, v in _registered_blocks.items()
        }

    @classmethod
    def get_instance(cls) -> "WS_Block_Type_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, name: str | WS_Block_Type, args: dict[str, Any] | None = None) -> WS_Block_Type:
        bt = name if isinstance(name, WS_Block_Type) else WS_Block_Type(name, args)
        self.registered_block_types[bt.name] = bt
        return bt

    def unregister(self, name: str) -> WS_Block_Type | bool:
        return self.registered_block_types.pop(name, False)

    def get_registered(self, name: str) -> WS_Block_Type | None:
        return self.registered_block_types.get(name)

    def get_all_registered(self) -> dict[str, WS_Block_Type]:
        return dict(self.registered_block_types)

    def is_registered(self, name: str) -> bool:
        return name in self.registered_block_types


WP_Block_Type_Registry = WS_Block_Type_Registry
