"""
Workshop Category Walker (`ws_includes/class_walker_category.py`).
Python equivalent of `wp-includes/class-walker-category.php`.
"""

from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_html


class Walker_Category(WS_Walker):
    tree_type = "category"
    db_fields = {"parent": "parent", "id": "term_id"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        name = esc_html(str(item.get("name", "") if isinstance(item, dict) else item))
        slug = item.get("slug", "") if isinstance(item, dict) else ""
        output.append(f'<li class="cat-item"><a href="/category/{slug}/">{name}</a>')
