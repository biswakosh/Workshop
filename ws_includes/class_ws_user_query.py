"""
Workshop User Query Class (`ws_includes/class_ws_user_query.py`).
Python equivalent of `wp-includes/class-wp-user-query.php`.
"""

from typing import Any
from ws_includes.user import get_users


class WS_User_Query:
    """Core class used for querying users."""

    def __init__(self, query: dict[str, Any] | None = None) -> None:
        self.query_vars = dict(query or {})
        self.results = get_users(self.query_vars)
        self.total_users = len(self.results)

    def get_results(self) -> list[Any]:
        return self.results

    def get_total(self) -> int:
        return self.total_users


WP_User_Query = WS_User_Query
