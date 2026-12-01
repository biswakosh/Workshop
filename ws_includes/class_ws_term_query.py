"""
Workshop Term Query Class (`ws_includes/class_ws_term_query.py`).
Python equivalent of `wp-includes/class-wp-term-query.php`.
"""

from typing import Any
from ws_includes.taxonomy import get_terms


class WS_Term_Query:
    """Class used for querying taxonomy terms."""

    def __init__(self, query: dict[str, Any] | None = None) -> None:
        self.query_vars = dict(query or {})
        self.terms = self.query(self.query_vars)

    def query(self, query_args: dict[str, Any]) -> list[Any]:
        self.query_vars = dict(query_args)
        taxonomy = self.query_vars.get("taxonomy", "category")
        if isinstance(taxonomy, list):
            taxonomy = taxonomy[0] if taxonomy else "category"
        self.terms = get_terms(str(taxonomy), self.query_vars)
        return self.terms

    def get_terms(self) -> list[Any]:
        return self.terms


WP_Term_Query = WS_Term_Query
