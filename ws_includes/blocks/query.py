"""Core Query Loop Block (`ws_includes/blocks/query.py`)."""
from typing import Any
from ws_includes.formatting import esc_html, esc_url
from ws_includes.query import WS_Query


def render_block_core_query(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    if content:
        return f'<div class="ws-block-query wp-block-query">{content}</div>'
    q_args = (attrs or {}).get("query", {})
    q = WS_Query(post_type=str(q_args.get("postType", "post")), posts_per_page=int(q_args.get("perPage", 10)))
    items = "".join(f'<li><a href="{esc_url(p["permalink"])}">{esc_html(p["post_title"])}</a></li>' for p in q.posts)
    return f'<div class="ws-block-query wp-block-query"><ul>{items}</ul></div>'
