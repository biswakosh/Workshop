"""
Workshop Page Walker (`ws_includes/class_walker_page.py`).
Python equivalent of `wp-includes/class-walker-page.php`.
"""

from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_html
from ws_includes.query import get_permalink


class Walker_Page(WS_Walker):
    tree_type = "page"
    db_fields = {"parent": "post_parent", "id": "ID"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        title = esc_html(str(item.get("post_title", "") if isinstance(item, dict) else item))
        url = get_permalink(item) if isinstance(item, dict) else "#"
        output.append(f'<li class="page_item"><a href="{url}">{title}</a>')
