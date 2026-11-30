"""
Workshop Navigation Menu APIs (`ws_includes/nav_menu.py`).
Python equivalent of WordPress `wp-includes/nav-menu.php`.
"""

from typing import Any
from ws_includes.db import get_option
from ws_includes.formatting import esc_html, esc_url


def wp_nav_menu(args: dict[str, Any] | None = None) -> str:
    """Display a navigation menu."""
    params = dict(args or {})
    menu_items = get_option("ws_nav_menu", [
        {"label": "Home", "url": "/"},
        {"label": "Blog", "url": "/"},
        {"label": "Sample Page", "url": "/sample-page/"},
    ])
    if not isinstance(menu_items, list):
        menu_items = []

    lis = "".join(
        f'<li class="menu-item"><a href="{esc_url(item.get("url", "/"))}">{esc_html(item.get("label", "Link"))}</a></li>'
        for item in menu_items
    )
    container_class = params.get("container_class", "menu-container")
    menu_class = params.get("menu_class", "menu")
    html = f'<nav class="{esc_html(container_class)}"><ul class="{esc_html(menu_class)}">{lis}</ul></nav>'
    if params.get("echo", True):
        print(html, end="")
    return html


def wp_get_nav_menu_items(menu: Any, args: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Retrieve all navigation menu items for a given menu."""
    items = get_option("ws_nav_menu", [])
    return list(items) if isinstance(items, list) else []
