"""
Workshop Rewrite Rules API (`ws_includes/rewrite.py`).
Python equivalent of `wp-includes/rewrite.php` and `class-wp-rewrite.php`.
"""

from typing import Any
from ws_includes.db import get_option, update_option


class WS_Rewrite:
    """Manages Workshop permalink structures and rewrite rules."""

    def __init__(self) -> None:
        self.rules: dict[str, str] = {}

    @property
    def permalink_structure(self) -> str:
        return str(get_option("permalink_structure", "/%postname%/"))

    def add_rewrite_rule(self, regex: str, query: str, after: str = "bottom") -> None:
        self.rules[regex] = query

    def flush_rules(self, hard: bool = True) -> None:
        update_option("rewrite_rules", self.rules)


_ws_rewrite = WS_Rewrite()
WP_Rewrite = WS_Rewrite


def add_rewrite_rule(regex: str, query: str, after: str = "bottom") -> None:
    _ws_rewrite.add_rewrite_rule(regex, query, after)


def flush_rewrite_rules(hard: bool = True) -> None:
    _ws_rewrite.flush_rules(hard)
