"""
Workshop Tree Walker Base Class (`ws_includes/class_ws_walker.py`).
Python equivalent of `wp-includes/class-wp-walker.php`.
"""

from typing import Any


class WS_Walker:
    """Base class for displaying hierarchical trees of items (menus, categories, pages, comments)."""

    tree_type: str = ""
    db_fields: dict[str, str] = {"parent": "parent", "id": "id"}

    def start_lvl(self, output: list[str], depth: int = 0, args: dict[str, Any] | None = None) -> None:
        output.append("<ul>")

    def end_lvl(self, output: list[str], depth: int = 0, args: dict[str, Any] | None = None) -> None:
        output.append("</ul>")

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        label = item.get("title", item.get("name", "")) if isinstance(item, dict) else str(item)
        output.append(f"<li>{label}")

    def end_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        output.append("</li>")

    def walk(self, elements: list[Any], max_depth: int = 0, *args: Any) -> str:
        output: list[str] = []
        id_field = self.db_fields.get("id", "id")
        parent_field = self.db_fields.get("parent", "parent")
        children_map: dict[Any, list[Any]] = {}
        top: list[Any] = []
        for el in elements:
            pid = el.get(parent_field, 0) if isinstance(el, dict) else getattr(el, parent_field, 0)
            if not pid:
                top.append(el)
            else:
                children_map.setdefault(pid, []).append(el)

        def _render(items: list[Any], depth: int) -> None:
            for el in items:
                self.start_el(output, el, depth)
                eid = el.get(id_field) if isinstance(el, dict) else getattr(el, id_field, None)
                kids = children_map.get(eid, []) if eid is not None else []
                if kids and (max_depth == 0 or depth + 1 < max_depth):
                    self.start_lvl(output, depth)
                    _render(kids, depth + 1)
                    self.end_lvl(output, depth)
                self.end_el(output, el, depth)

        _render(top, 0)
        return "".join(output)


Walker = WS_Walker
