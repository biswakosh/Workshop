"""
Workshop Block Type Class (`ws_includes/class_ws_block_type.py`).
Python equivalent of `wp-includes/class-wp-block-type.php`.
"""

from typing import Any, Callable


class WS_Block_Type:
    """Core class representing a registered block type."""

    def __init__(self, block_type: str, args: dict[str, Any] | None = None) -> None:
        args = args or {}
        self.name: str = block_type
        self.title: str = str(args.get("title", block_type))
        self.category: str = str(args.get("category", "common"))
        self.description: str = str(args.get("description", ""))
        self.attributes: dict[str, Any] = dict(args.get("attributes", {}))
        self.supports: dict[str, Any] = dict(args.get("supports", {}))
        self.uses_context: list[str] = list(args.get("uses_context", []))
        self.provides_context: dict[str, str] = dict(args.get("provides_context", {}))
        self.render_callback: Callable | None = args.get("render_callback")

    def render(self, attributes: dict[str, Any] | None = None, content: str = "") -> str:
        if callable(self.render_callback):
            return str(self.render_callback(attributes or {}, content))
        return content

    def is_dynamic(self) -> bool:
        return callable(self.render_callback)


WP_Block_Type = WS_Block_Type
