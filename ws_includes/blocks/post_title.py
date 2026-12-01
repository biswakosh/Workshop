"""Core Post Title Block (`ws_includes/blocks/post_title.py`)."""
from typing import Any
from ws_includes.formatting import esc_html
from ws_includes.post_template import get_the_title


def render_block_core_post_title(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    level = int((attrs or {}).get("level", 2))
    title = esc_html(get_the_title() or "")
    return f'<h{level} class="ws-block-post-title wp-block-post-title">{title}</h{level}>'
