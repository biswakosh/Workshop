"""Core Post Date Block (`ws_includes/blocks/post_date.py`)."""
from typing import Any
from ws_includes.formatting import esc_html
from ws_includes.post_template import get_the_date


def render_block_core_post_date(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    dt = esc_html(get_the_date() or "")
    return f'<div class="ws-block-post-date wp-block-post-date"><time>{dt}</time></div>'
