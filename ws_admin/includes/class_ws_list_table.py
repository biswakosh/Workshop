"""
Workshop List Table Base Class (`ws_admin/includes/class_ws_list_table.py`).
Python equivalent of `wp-admin/includes/class-wp-list-table.php`.
"""

from typing import Any
from ws_includes.formatting import esc_attr, esc_html


class WS_List_Table:
    """Base class for displaying structured administrative tables in Workshop Admin."""

    def __init__(self, args: dict[str, Any] | None = None) -> None:
        args = args or {}
        self.singular: str = str(args.get("singular", "item"))
        self.plural: str = str(args.get("plural", "items"))
        self.items: list[dict[str, Any]] = []
        self._pagination_args: dict[str, int] = {"total_items": 0, "per_page": 20, "total_pages": 1}

    def get_columns(self) -> dict[str, str]:
        return {"cb": "", "title": "Title", "date": "Date"}

    def get_bulk_actions(self) -> dict[str, str]:
        return {}

    def prepare_items(self) -> None:
        self._pagination_args["total_items"] = len(self.items)

    def column_default(self, item: dict[str, Any], column_name: str) -> str:
        return esc_html(str(item.get(column_name, "")))

    def column_cb(self, item: dict[str, Any]) -> str:
        item_id = item.get("ID") or item.get("id") or ""
        return f'<input type="checkbox" name="{esc_attr(self.singular)}[]" value="{esc_attr(str(item_id))}" />'

    def render(self) -> str:
        cols = self.get_columns()
        headers = "".join(f"<th>{esc_html(label)}</th>" for label in cols.values())
        rows_html = ""
        for item in self.items:
            cells = ""
            for col_key in cols:
                method = getattr(self, f"column_{col_key}", None)
                val = method(item) if callable(method) else self.column_default(item, col_key)
                cells += f"<td>{val}</td>"
            rows_html += f"<tr>{cells}</tr>"
        if not rows_html:
            rows_html = f'<tr><td colspan="{len(cols)}" class="ws-muted" style="text-align:center;padding:24px;">No {esc_html(self.plural)} found.</td></tr>'
        return (
            '<div class="ws-table-wrap"><table class="ws-table">'
            f"<thead><tr>{headers}</tr></thead>"
            f"<tbody>{rows_html}</tbody>"
            "</table></div>"
        )
