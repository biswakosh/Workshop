"""
Workshop Bookmarks Template Tags (`ws_includes/bookmark_template.py`).
Python equivalent of `wp-includes/bookmark-template.php`.
"""

from typing import Any
from ws_includes.bookmark import get_bookmarks
from ws_includes.formatting import esc_attr, esc_html


def wp_list_bookmarks(args: dict[str, Any] | None = None) -> str:
    items = get_bookmarks(args)
    links = [
        f'<li><a href="{esc_attr(str(b.get("link_url", "#")))}">{esc_html(str(b.get("link_name", "")))}</a></li>'
        for b in items
    ]
    return f'<ul class="ws-bookmarks">{"".join(links)}</ul>'
