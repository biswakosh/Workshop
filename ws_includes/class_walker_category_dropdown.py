"""
Workshop Category Dropdown Walker (`ws_includes/class_walker_category_dropdown.py`).
Python equivalent of `wp-includes/class-walker-category-dropdown.php`.
"""

from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_attr, esc_html


class Walker_CategoryDropdown(WS_Walker):
    tree_type = "category"
    db_fields = {"parent": "parent", "id": "term_id"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        tid = item.get("term_id", "") if isinstance(item, dict) else ""
        name = esc_html(str(item.get("name", "") if isinstance(item, dict) else item))
        pad = "&nbsp;" * (depth * 3)
        output.append(f'<option value="{esc_attr(str(tid))}">{pad}{name}</option>')
