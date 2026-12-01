"""
Workshop Core Widgets (`ws_includes/widgets/core_widgets.py`).
Python equivalents of `wp-includes/widgets/class-wp-widget-*.php`.
"""

from typing import Any


class WS_Widget:
    """Base Workshop Widget class."""

    id_base: str = "base"
    name: str = "Widget"

    def widget(self, args: dict[str, Any], instance: dict[str, Any]) -> str:
        return ""


class WS_Widget_Search(WS_Widget):
    id_base = "search"
    name = "Search"

    def widget(self, args: dict[str, Any], instance: dict[str, Any]) -> str:
        return '<form role="search" method="get" action="/"><input type="search" name="s" placeholder="Search…" /><button type="submit">Go</button></form>'


class WS_Widget_Recent_Posts(WS_Widget):
    id_base = "recent-posts"
    name = "Recent Posts"


class WS_Widget_Categories(WS_Widget):
    id_base = "categories"
    name = "Categories"


class WS_Widget_Custom_HTML(WS_Widget):
    id_base = "custom_html"
    name = "Custom HTML"


WP_Widget = WS_Widget
WP_Widget_Search = WS_Widget_Search
WP_Widget_Recent_Posts = WS_Widget_Recent_Posts
WP_Widget_Categories = WS_Widget_Categories
WP_Widget_Custom_HTML = WS_Widget_Custom_HTML
