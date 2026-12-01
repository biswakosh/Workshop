"""
Workshop Block Parser Frame (`ws_includes/class_ws_block_parser_frame.py`).
Python equivalent of `wp-includes/class-wp-block-parser-frame.php`.
"""

from typing import Any


class WS_Block_Parser_Frame:
    """Holds partial block stack state during parsing."""

    def __init__(
        self,
        block: Any,
        token_start: int,
        token_length: int,
        prev_offset: int | None = None,
        leading_html_start: int | None = None,
    ) -> None:
        self.block = block
        self.token_start = token_start
        self.token_length = token_length
        self.prev_offset = (token_start + token_length) if prev_offset is None else prev_offset
        self.leading_html_start = leading_html_start


WP_Block_Parser_Frame = WS_Block_Parser_Frame
