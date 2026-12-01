"""
Workshop Block List (`ws_includes/class_ws_block_list.py`).
Python equivalent of `wp-includes/class-wp-block-list.php`.
"""

from typing import Any, Iterator
from ws_includes.class_ws_block import WS_Block


class WS_Block_List:
    """Iterable list container of WS_Block instances."""

    def __init__(self, blocks: list[dict[str, Any]], available_context: dict[str, Any] | None = None) -> None:
        self.blocks = [WS_Block(b, available_context) for b in blocks if isinstance(b, dict)]

    def __iter__(self) -> Iterator[WS_Block]:
        return iter(self.blocks)

    def __len__(self) -> int:
        return len(self.blocks)

    def __getitem__(self, index: int) -> WS_Block:
        return self.blocks[index]


WP_Block_List = WS_Block_List
