"""
Workshop Nav Menu Walker (`ws_includes/class_walker_nav_menu.py`).
Python equivalent of `wp-includes/class-walker-nav-menu.php`.
"""

from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_attr, esc_html


class Walker_Nav_Menu(WS_Walker):
    tree_type = "nav_menu_item"
    db_fields = {"parent": "menu_item_parent", "id": "ID"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        title = esc_html(str(item.get("title", "") if isinstance(item, dict) else item))
        url = esc_attr(str(item.get("url", "#") if isinstance(item, dict) else "#"))
        output.append(f'<li class="menu-item"><a href="{url}">{title}</a>')
