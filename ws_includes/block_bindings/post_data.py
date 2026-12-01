"""
Post Data Block Bindings Source (`ws_includes/block_bindings/post_data.py`).
Python equivalent of `wp-includes/block-bindings/post-data.php`.
"""

from typing import Any
from ws_includes.query import get_permalink, get_post_by_id


def get_post_data_value(source_args: dict[str, Any], block_instance: Any, attribute_name: str = "") -> Any:
    field = source_args.get("field") or source_args.get("key")
    if not field:
        return None
    ctx = getattr(block_instance, "context", None)
    if ctx is None and isinstance(block_instance, dict):
        ctx = block_instance.get("context", {})
    post_id = (ctx or {}).get("postId")
    if not post_id:
        return None
    post = get_post_by_id(int(post_id))
    if not post:
        return None
    if field in ("link", "url"):
        return get_permalink(post)
    if field == "date":
        return post.get("post_date", "")
    if field == "modified":
        return post.get("post_modified", "")
    if field == "title":
        return post.get("post_title", "")
    if field == "excerpt":
        return post.get("post_excerpt", "")
    return post.get(field)


def register_block_bindings_post_data_source() -> None:
    from ws_includes.block_bindings import register_block_bindings_source

    register_block_bindings_source(
        "core/post-data",
        {
            "label": "Post Data",
            "get_value_callback": get_post_data_value,
            "uses_context": ["postId", "postType"],
        },
    )
