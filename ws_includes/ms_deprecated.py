"""
Workshop Multisite Deprecated Functions (`ws_includes/ms_deprecated.py`).
Python equivalent of `wp-includes/ms-deprecated.php`.
"""

from ws_includes.ms_blogs import get_blog_details


def get_blog_list(start: int = 0, num: int = 10) -> list[dict]:
    return [get_blog_details(1)]
