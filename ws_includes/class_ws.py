"""
Workshop Core Environment Controller (`ws_includes/class_ws.py`).
Python equivalent of `wp-includes/class-wp.php`.
"""

from typing import Any
from ws_includes.hooks import do_action, apply_filters
from ws_includes.query import WS_Query


class WS:
    """Workshop Main Request Coordinator (WP class equivalent)."""

    def __init__(self) -> None:
        self.public_query_vars: list[str] = [
            "m", "p", "posts", "w", "cat", "withcomments", "withoutcomments",
            "s", "search", "exact", "sentence", "calendar", "page", "paged",
            "more", "tb", "pb", "author", "order", "orderby", "year",
            "monthnum", "day", "hour", "minute", "second", "name",
            "category_name", "tag", "feed", "author_name", "pagename",
            "page_id", "error", "attachment", "attachment_id", "subpost",
            "subpost_id", "preview", "robots", "favicon", "taxonomy", "term",
            "cpage", "post_type", "embed",
        ]
        self.private_query_vars: list[str] = ["offset", "posts_per_page", "post_status"]
        self.query_vars: dict[str, Any] = {}
        self.request: str = ""
        self.matched_rule: str = ""
        self.matched_query: str = ""
        self.did_permalink: bool = False

    def init(self) -> None:
        do_action("init")

    def parse_request(self, extra_query_vars: dict[str, Any] | None = None) -> bool:
        self.query_vars = apply_filters("request", dict(extra_query_vars or {}))
        do_action("parse_request", self)
        return True

    def query_posts(self) -> WS_Query:
        return WS_Query(
            post_type=str(self.query_vars.get("post_type", "post")),
            post_status=str(self.query_vars.get("post_status", "publish")),
            posts_per_page=int(self.query_vars.get("posts_per_page", 10)),
            paged=int(self.query_vars.get("paged", 1)),
            category_slug=str(self.query_vars.get("category_name", "")),
            tag_slug=str(self.query_vars.get("tag", "")),
            search=str(self.query_vars.get("s", "")),
        )

    def send_headers(self) -> None:
        do_action("send_headers", self)

    def main(self, query_args: dict[str, Any] | None = None) -> WS_Query:
        self.init()
        self.parse_request(query_args)
        self.send_headers()
        q = self.query_posts()
        do_action("wp", self)
        return q


WP = WS
