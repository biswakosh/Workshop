"""
Workshop Block Parser (`ws_includes/class_ws_block_parser.py`).
Python equivalent of `wp-includes/class-wp-block-parser.php`.
"""

from typing import Any
from ws_includes.blocks import parse_blocks


class WS_Block_Parser:
    """Parses a document and constructs a list of parsed block objects."""

    def __init__(self) -> None:
        self.document: str = ""
        self.offset: int = 0
        self.output: list[dict[str, Any]] = []

    def parse(self, document: str) -> list[dict[str, Any]]:
        self.document = document
        self.output = parse_blocks(document)
        return self.output


WP_Block_Parser = WS_Block_Parser
