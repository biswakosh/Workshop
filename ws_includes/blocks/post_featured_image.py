"""Core Post Featured Image Block (`ws_includes/blocks/post_featured_image.py`)."""
from typing import Any
from ws_includes.media import get_the_post_thumbnail
from ws_includes.post_template import get_the_ID


def render_block_core_post_featured_image(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    img = get_the_post_thumbnail(get_the_ID())
    return f'<figure class="ws-block-post-featured-image wp-block-post-featured-image">{img}</figure>' if img else ""
