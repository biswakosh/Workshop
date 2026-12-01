"""
Workshop Block Instance (`ws_includes/class_ws_block.py`).
Python equivalent of `wp-includes/class-wp-block.php`.
"""

from typing import Any
from ws_includes.blocks import render_block


class WS_Block:
    """Class representing a parsed instance of a block."""

    def __init__(self, block: dict[str, Any], available_context: dict[str, Any] | None = None) -> None:
        self.parsed_block = dict(block)
        self.name: str = str(block.get("blockName") or "")
        self.attributes: dict[str, Any] = dict(block.get("attrs") or {})
        self.context: dict[str, Any] = dict(available_context or {})
        self.inner_blocks: list["WS_Block"] = [
            WS_Block(ib, self.context) for ib in (block.get("innerBlocks") or []) if isinstance(ib, dict)
        ]
        self.inner_html: str = str(block.get("innerHTML") or "")
        self.inner_content: list[Any] = list(block.get("innerContent") or [])

    def render(self, options: dict[str, Any] | None = None) -> str:
        return render_block(self.parsed_block)


WP_Block = WS_Block
