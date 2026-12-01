"""
Workshop Core Server-Side Blocks (`ws_includes/blocks/core_blocks.py`).
Python equivalents of `wp-includes/blocks/*.php` (`site-title`, `search`, `latest-posts`, `categories`, `navigation`).
"""

from typing import Any
from ws_includes.db import get_option
from ws_includes.formatting import esc_html, esc_url
from ws_includes.query import WS_Query, get_terms


def render_block_core_site_title(attrs: dict[str, Any], inner_html: str = "") -> str:
    name = str(get_option("blogname", "Workshop"))
    return f'<h1 class="ws-block-site-title wp-block-site-title"><a href="/">{esc_html(name)}</a></h1>'


def render_block_core_search(attrs: dict[str, Any], inner_html: str = "") -> str:
    placeholder = str(attrs.get("placeholder", "Search…"))
    return (
        '<form role="search" method="get" action="/" class="ws-block-search wp-block-search">'
        f'<input type="search" name="s" placeholder="{esc_html(placeholder)}" />'
        '<button type="submit">Search</button></form>'
    )


def render_block_core_latest_posts(attrs: dict[str, Any], inner_html: str = "") -> str:
    count = int(attrs.get("postsToShow", 5))
    posts = WS_Query(post_type="post", posts_per_page=count).posts
    lis = "".join(f'<li><a href="{esc_url(p["permalink"])}">{esc_html(p["post_title"])}</a></li>' for p in posts)
    return f'<ul class="ws-block-latest-posts wp-block-latest-posts">{lis}</ul>'


def render_block_core_categories(attrs: dict[str, Any], inner_html: str = "") -> str:
    cats = get_terms("category")
    lis = "".join(f'<li><a href="/category/{esc_url(c["slug"])}/">{esc_html(c["name"])}</a> ({c["count"]})</li>' for c in cats)
    return f'<ul class="ws-block-categories wp-block-categories">{lis}</ul>'


CORE_BLOCK_RENDERERS = {
    "core/site-title": render_block_core_site_title,
    "core/search": render_block_core_search,
    "core/latest-posts": render_block_core_latest_posts,
    "core/categories": render_block_core_categories,
}
