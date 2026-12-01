"""
Workshop Date Query Builder (`ws_includes/class_ws_date_query.py`).
Python equivalent of `wp-includes/class-wp-date-query.php`.
"""

from typing import Any


class WS_Date_Query:
    """Class for generating SQL clauses filtering posts or comments by date."""

    def __init__(self, date_query: list[dict[str, Any]] | None = None, default_column: str = "post_date") -> None:
        self.queries = list(date_query or [])
        self.column = default_column

    def get_sql(self) -> str:
        clauses: list[str] = []
        for q in self.queries:
            if not isinstance(q, dict):
                continue
            if "year" in q:
                clauses.append(f"strftime('%Y', {self.column}) = '{int(q['year']):04d}'")
            if "monthnum" in q:
                clauses.append(f"strftime('%m', {self.column}) = '{int(q['monthnum']):02d}'")
            if "day" in q:
                clauses.append(f"strftime('%d', {self.column}) = '{int(q['day']):02d}'")
            if "after" in q:
                clauses.append(f"{self.column} > '{q['after']}'")
            if "before" in q:
                clauses.append(f"{self.column} < '{q['before']}'")
        return (" AND " + " AND ".join(clauses)) if clauses else ""


WP_Date_Query = WS_Date_Query
