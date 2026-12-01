"""
Workshop Meta Query Builder (`ws_includes/class_ws_meta_query.py`).
Python equivalent of `wp-includes/class-wp-meta-query.php`.
"""

from typing import Any


class WS_Meta_Query:
    """Core class used to implement meta queries for posts, users, terms, and comments."""

    def __init__(self, meta_query: list[Any] | dict[str, Any] | None = None) -> None:
        self.queries: list[dict[str, Any]] = []
        self.relation: str = "AND"
        if isinstance(meta_query, dict):
            self.relation = str(meta_query.get("relation", "AND")).upper()
            self.queries = [v for k, v in meta_query.items() if k != "relation" and isinstance(v, dict)]
        elif isinstance(meta_query, list):
            self.queries = [q for q in meta_query if isinstance(q, dict)]

    def get_sql(self, meta_type: str, primary_table: str, primary_id_column: str) -> dict[str, str]:
        if not self.queries:
            return {"join": "", "where": ""}
        joins: list[str] = []
        clauses: list[str] = []
        for idx, q in enumerate(self.queries):
            alias = f"mt{idx}"
            key = q.get("key", "")
            val = q.get("value", "")
            compare = str(q.get("compare", "=")).upper()
            if compare not in ("=", "!=", ">", ">=", "<", "<=", "LIKE", "NOT LIKE"):
                compare = "="
            joins.append(f" LEFT JOIN ws_{meta_type}meta AS {alias} ON ({primary_table}.{primary_id_column} = {alias}.{meta_type}_id)")
            if key:
                clauses.append(f"({alias}.meta_key = '{key}' AND {alias}.meta_value {compare} '{val}')")
        op = " OR " if self.relation == "OR" else " AND "
        where_sql = f" AND ({op.join(clauses)})" if clauses else ""
        return {"join": "".join(joins), "where": where_sql}


WP_Meta_Query = WS_Meta_Query
