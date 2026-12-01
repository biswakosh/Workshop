"""
Workshop Multisite Blog Helpers (`ws_includes/ms_blogs.py`).
Python equivalent of `wp-includes/ms-blogs.php`.
"""

from typing import Any
from ws_includes.db import get_option, update_option


def get_blog_details(blog_id: int = 1) -> dict[str, Any]:
    return {
        "blog_id": int(blog_id),
        "blogname": get_option("blogname", "Workshop Site"),
        "siteurl": get_option("siteurl", "http://localhost:3000"),
    }


def get_blog_option(blog_id: int, option: str, default: Any = False) -> Any:
    return get_option(option, default)


def update_blog_option(blog_id: int, option: str, value: Any) -> bool:
    update_option(option, value)
    return True


def switch_to_blog(new_blog_id: int) -> bool:
    return True


def restore_current_blog() -> bool:
    return True
