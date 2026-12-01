"""Core Post Excerpt Block (`ws_includes/blocks/post_excerpt.py`)."""
from typing import Any
from ws_includes.formatting import esc_html
from ws_includes.post_template import get_the_excerpt


def render_block_core_post_excerpt(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    excerpt = esc_html(get_the_excerpt() or "")
    return f'<div class="ws-block-post-excerpt wp-block-post-excerpt"><p>{excerpt}</p></div>'
