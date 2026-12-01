"""Category Checklist Walker (`ws_admin/includes/class_walker_category_checklist.py`)."""
from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_attr, esc_html


class Walker_Category_Checklist(WS_Walker):
    tree_type = "category"
    db_fields = {"parent": "parent", "id": "term_id"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        opts = args or {}
        selected_cats = list(opts.get("selected_cats", []))
        tid = item.get("term_id", 0) if isinstance(item, dict) else 0
        name = esc_html(str(item.get("name", "") if isinstance(item, dict) else item))
        checked = " checked='checked'" if tid in selected_cats else ""
        tax = opts.get("taxonomy", "category")
        output.append(
            f'<li id="{tax}-{tid}"><label class="selectit">'
            f'<input value="{tid}" type="checkbox" name="post_category[]" id="in-{tax}-{tid}"{checked} /> {name}</label>'
        )
