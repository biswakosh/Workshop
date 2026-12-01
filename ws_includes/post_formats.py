"""
Workshop Post Formats API (`ws_includes/post_formats.py`).
Python equivalent of `wp-includes/post-formats.php`.
"""

from typing import Any
from ws_includes.taxonomy import get_the_terms, wp_set_object_terms


def get_post_format_strings() -> dict[str, str]:
    return {
        "standard": "Standard",
        "aside": "Aside",
        "chat": "Chat",
        "gallery": "Gallery",
        "link": "Link",
        "image": "Image",
        "quote": "Quote",
        "status": "Status",
        "video": "Video",
        "audio": "Audio",
    }


def get_post_format(post_id: int) -> str | bool:
    terms = get_the_terms(post_id, "post_format")
    if not terms:
        return False
    slug = str(terms[0].get("slug", ""))
    return slug.replace("post-format-", "") if slug else False


def set_post_format(post_id: int, format_name: str) -> Any:
    if not format_name or format_name == "standard":
        return wp_set_object_terms(post_id, [], "post_format")
    return wp_set_object_terms(post_id, [f"post-format-{format_name}"], "post_format")
