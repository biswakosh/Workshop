"""Nav Menu Checklist Walker (`ws_admin/includes/class_walker_nav_menu_checklist.py`)."""
from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_attr, esc_html


class Walker_Nav_Menu_Checklist(WS_Walker):
    tree_type = "nav_menu_item"
    db_fields = {"parent": "menu_item_parent", "id": "ID"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        iid = item.get("ID", 0) if isinstance(item, dict) else 0
        title = esc_html(str(item.get("post_title", item.get("title", "")) if isinstance(item, dict) else item))
        output.append(f'<li><label><input type="checkbox" value="{iid}" /> {title}</label>')
