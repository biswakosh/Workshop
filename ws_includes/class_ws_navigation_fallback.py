"""
Workshop Navigation Fallback (`ws_includes/class_ws_navigation_fallback.py`).
Python equivalent of `wp-includes/class-wp-navigation-fallback.php`.
"""

from typing import Any
from ws_includes.query import WS_Query


class WS_Navigation_Fallback:
    """Provides fallback navigation items when no explicit ws_navigation post exists."""

    @staticmethod
    def get_fallback() -> dict[str, Any] | None:
        q = WS_Query(post_type="wp_navigation", post_status="publish", posts_per_page=1)
        if q.posts:
            return q.posts[0]
        return {"ID": 0, "post_title": "Primary Navigation", "post_content": "<!-- wp:page-list /-->"}


WP_Navigation_Fallback = WS_Navigation_Fallback
