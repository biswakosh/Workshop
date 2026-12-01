"""
Workshop Post Thumbnail Template Tags (`ws_includes/post_thumbnail_template.py`).
Python equivalent of `wp-includes/post-thumbnail-template.php`.
"""

from ws_includes.media import (
    get_post_thumbnail_id,
    get_the_post_thumbnail,
    get_the_post_thumbnail_url,
    has_post_thumbnail,
    set_post_thumbnail,
    the_post_thumbnail,
)

__all__ = [
    "has_post_thumbnail",
    "get_post_thumbnail_id",
    "set_post_thumbnail",
    "get_the_post_thumbnail_url",
    "get_the_post_thumbnail",
    "the_post_thumbnail",
]
