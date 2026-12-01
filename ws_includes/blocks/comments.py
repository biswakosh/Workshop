"""Core Comments Block (`ws_includes/blocks/comments.py`)."""
from typing import Any
from ws_includes.comment_template import comment_form


def render_block_core_comments(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    return f'<div class="ws-block-comments wp-block-comments">{content or comment_form()}</div>'
