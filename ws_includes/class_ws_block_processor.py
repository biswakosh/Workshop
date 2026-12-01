"""
Workshop Streaming Block Processor (`ws_includes/class_ws_block_processor.py`).
Python equivalent of `wp-includes/class-wp-block-processor.php`.
"""

from typing import Any
from ws_includes.blocks import parse_blocks


class WS_Block_Processor:
    """Iterative cursor over parsed block tokens inside HTML/block documents."""

    def __init__(self, source_html: str) -> None:
        self.source_html = source_html
        self.blocks = parse_blocks(source_html)
        self.index = -1

    def next_block(self) -> bool:
        self.index += 1
        return self.index < len(self.blocks)

    def get_block_type(self) -> str | None:
        if 0 <= self.index < len(self.blocks):
            return self.blocks[self.index].get("blockName")
        return None

    def get_block(self) -> dict[str, Any] | None:
        if 0 <= self.index < len(self.blocks):
            return self.blocks[self.index]
        return None


WP_Block_Processor = WS_Block_Processor
