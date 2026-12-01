"""Sitemaps Posts Provider (`ws_includes/sitemaps/providers/class_ws_sitemaps_posts.py`)."""
from typing import Any
from ws_includes.query import WS_Query, get_permalink


class WS_Sitemaps_Posts:
    def __init__(self, post_type: str = "post") -> None:
        self.object_type = post_type

    def get_url_list(self, page_num: int = 1) -> list[dict[str, Any]]:
        q = WS_Query(post_type=self.object_type, post_status="publish", posts_per_page=100, paged=page_num)
        return [{"loc": get_permalink(p), "lastmod": p.get("post_modified")} for p in q.posts]


WP_Sitemaps_Posts = WS_Sitemaps_Posts
