"""
Workshop Comment Query Class (`ws_includes/class_ws_comment_query.py`).
Python equivalent of `wp-includes/class-wp-comment-query.php`.
"""

from typing import Any
from ws_includes.comment import get_comments


class WS_Comment_Query:
    """Core class used for querying comments."""

    def __init__(self, query: dict[str, Any] | None = None) -> None:
        self.query_vars = dict(query or {})
        self.comments = self.query(self.query_vars)

    def query(self, query_args: dict[str, Any]) -> list[Any]:
        self.query_vars = dict(query_args)
        self.comments = get_comments(self.query_vars)
        return self.comments

    def get_comments(self) -> list[Any]:
        return self.comments


WP_Comment_Query = WS_Comment_Query
