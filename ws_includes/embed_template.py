"""
Workshop Embed Iframe Template (`ws_includes/embed_template.py`).
Python equivalent of `wp-includes/embed-template.php`.
"""

from typing import Any
from ws_includes.formatting import esc_html
from ws_includes.query import get_permalink


def render_embed_template(post: dict[str, Any]) -> str:
    title = esc_html(str(post.get("post_title", "Workshop Post")))
    excerpt = esc_html(str(post.get("excerpt_rendered", post.get("post_excerpt", ""))))
    url = get_permalink(post)
    return (
        f'<div class="ws-embed">'
        f'<p class="ws-embed-heading"><a href="{url}">{title}</a></p>'
        f'<div class="ws-embed-excerpt"><p>{excerpt}</p></div>'
        f'</div>'
    )
