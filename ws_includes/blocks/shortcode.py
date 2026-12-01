"""Core Shortcode Block (`ws_includes/blocks/shortcode.py`)."""
from typing import Any
from ws_includes.hooks import do_shortcode


def render_block_core_shortcode(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    return do_shortcode(content)
