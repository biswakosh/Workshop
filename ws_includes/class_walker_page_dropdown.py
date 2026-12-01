"""
Workshop Page Dropdown Walker (`ws_includes/class_walker_page_dropdown.py`).
Python equivalent of `wp-includes/class-walker-page-dropdown.php`.
"""

from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_attr, esc_html


class Walker_PageDropdown(WS_Walker):
    tree_type = "page"
    db_fields = {"parent": "post_parent", "id": "ID"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        pid = item.get("ID", "") if isinstance(item, dict) else ""
        title = esc_html(str(item.get("post_title", "") if isinstance(item, dict) else item))
        pad = "&nbsp;" * (depth * 3)
        output.append(f'<option value="{esc_attr(str(pid))}">{pad}{title}</option>')
