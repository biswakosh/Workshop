"""
Workshop Admin Bar & Frontend Toolbar (`ws_includes/admin_bar.py`).
Python equivalent of `wp-includes/admin-bar.php` and `class-wp-admin-bar.php`.
"""

from typing import Any
from ws_includes.formatting import esc_html, esc_url


class WS_Admin_Bar:
    def __init__(self) -> None:
        self.nodes: list[dict[str, str]] = [
            {"id": "ws-admin", "title": "Workshop Admin", "href": "/ws-admin/"},
            {"id": "new-post", "title": "+ New Post", "href": "/ws-admin/post-new"},
            {"id": "customize", "title": "Customize", "href": "/ws-admin/customize"},
        ]

    def add_node(self, args: dict[str, Any]) -> None:
        self.nodes.append({"id": str(args.get("id", "")), "title": str(args.get("title", "")), "href": str(args.get("href", "/ws-admin/"))})

    def render(self) -> str:
        links = "".join(f'<a href="{esc_url(n["href"])}">{esc_html(n["title"])}</a>' for n in self.nodes)
        return f'<div id="wsadminbar">{links}</div>'


WP_Admin_Bar = WS_Admin_Bar
