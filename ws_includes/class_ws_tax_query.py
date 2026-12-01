"""
Workshop Taxonomy Query Builder (`ws_includes/class_ws_tax_query.py`).
Python equivalent of `wp-includes/class-wp-tax-query.php`.
"""

from typing import Any


class WS_Tax_Query:
    """Core class used to implement taxonomy queries."""

    def __init__(self, tax_query: list[Any] | dict[str, Any] | None = None) -> None:
        self.queries: list[dict[str, Any]] = []
        self.relation: str = "AND"
        if isinstance(tax_query, dict):
            self.relation = str(tax_query.get("relation", "AND")).upper()
            self.queries = [v for k, v in tax_query.items() if k != "relation" and isinstance(v, dict)]
        elif isinstance(tax_query, list):
            self.queries = [q for q in tax_query if isinstance(q, dict)]

    def get_sql(self, primary_table: str, primary_id_column: str) -> dict[str, str]:
        if not self.queries:
            return {"join": "", "where": ""}
        joins: list[str] = []
        clauses: list[str] = []
        for idx, q in enumerate(self.queries):
            alias = f"tr{idx}"
            joins.append(f" LEFT JOIN ws_term_relationships AS {alias} ON ({primary_table}.{primary_id_column} = {alias}.object_id)")
            terms = q.get("terms", [])
            if isinstance(terms, (int, str)):
                terms = [terms]
            if terms:
                clauses.append(f"{alias}.term_taxonomy_id IN ({','.join(repr(str(t)) for t in terms)})")
        op = " OR " if self.relation == "OR" else " AND "
        where_sql = f" AND ({op.join(clauses)})" if clauses else ""
        return {"join": "".join(joins), "where": where_sql}


WP_Tax_Query = WS_Tax_Query
