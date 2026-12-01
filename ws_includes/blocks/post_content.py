"""Core Post Content Block (`ws_includes/blocks/post_content.py`)."""
from typing import Any
from ws_includes.post_template import get_the_content


def render_block_core_post_content(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    body = get_the_content() or content
    return f'<div class="ws-block-post-content wp-block-post-content">{body}</div>'
