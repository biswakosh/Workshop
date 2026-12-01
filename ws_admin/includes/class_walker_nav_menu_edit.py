"""Nav Menu Edit Walker (`ws_admin/includes/class_walker_nav_menu_edit.py`)."""
from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_attr, esc_html


class Walker_Nav_Menu_Edit(WS_Walker):
    tree_type = "nav_menu_item"
    db_fields = {"parent": "menu_item_parent", "id": "ID"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        iid = item.get("ID", 0) if isinstance(item, dict) else 0
        title = esc_html(str(item.get("post_title", item.get("title", "")) if isinstance(item, dict) else item))
        url = esc_attr(str(item.get("url", "#") if isinstance(item, dict) else "#"))
        output.append(
            f'<li id="menu-item-{iid}" class="menu-item menu-item-depth-{depth}">'
            f'<div class="menu-item-bar"><span class="item-title">{title}</span>'
            f'<input type="text" name="menu-item-url[{iid}]" value="{url}" /></div>'
        )
