"""
Workshop Term Object Class (`ws_includes/class_ws_term.py`).
Python equivalent of WordPress `wp-includes/class-wp-term.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.db import wsdb


class WS_Term:
    """Core class used to implement the Term object."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        raw = data or {}
        self.term_id: int = int(raw.get("term_id", 0))
        self.name: str = str(raw.get("name", ""))
        self.slug: str = str(raw.get("slug", ""))
        self.term_group: int = int(raw.get("term_group", 0))
        self.term_taxonomy_id: int = int(raw.get("term_taxonomy_id", self.term_id))
        self.taxonomy: str = str(raw.get("taxonomy", "category"))
        self.description: str = str(raw.get("description", ""))
        self.parent: int = int(raw.get("parent", 0))
        self.count: int = int(raw.get("count", 0))

    def to_dict(self) -> dict[str, Any]:
        return {
            "term_id": self.term_id,
            "name": self.name,
            "slug": self.slug,
            "term_group": self.term_group,
            "term_taxonomy_id": self.term_taxonomy_id,
            "taxonomy": self.taxonomy,
            "description": self.description,
            "parent": self.parent,
            "count": self.count,
        }

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item, None)

    def __setitem__(self, key: str, value: Any) -> None:
        setattr(self, key, value)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    @classmethod
    def get_instance(cls, term_id: int, taxonomy: str = "") -> Optional["WS_Term"]:
        p = ws_config.WS_TABLE_PREFIX
        if taxonomy:
            row = wsdb.get_row(
                f"""
                SELECT t.*, tt.term_taxonomy_id, tt.taxonomy, tt.description, tt.parent, tt.count
                FROM {p}terms t
                JOIN {p}term_taxonomy tt ON t.term_id = tt.term_id
                WHERE t.term_id = ? AND tt.taxonomy = ?
                """,
                (term_id, taxonomy),
            )
        else:
            row = wsdb.get_row(
                f"""
                SELECT t.*, tt.term_taxonomy_id, tt.taxonomy, tt.description, tt.parent, tt.count
                FROM {p}terms t
                LEFT JOIN {p}term_taxonomy tt ON t.term_id = tt.term_id
                WHERE t.term_id = ?
                """,
                (term_id,),
            )
        return cls(row) if row else None


# WordPress compatibility alias
WP_Term = WS_Term
