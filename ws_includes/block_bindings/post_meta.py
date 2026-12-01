"""
Post Meta Block Bindings Source (`ws_includes/block_bindings/post_meta.py`).
Python equivalent of `wp-includes/block-bindings/post-meta.php`.
"""

from typing import Any
from ws_includes.db import get_post_meta
from ws_includes.meta import is_protected_meta


def get_post_meta_binding_value(source_args: dict[str, Any], block_instance: Any, attribute_name: str = "") -> Any:
    key = source_args.get("key")
    if not key or is_protected_meta(str(key), "post"):
        return None
    ctx = getattr(block_instance, "context", None)
    if ctx is None and isinstance(block_instance, dict):
        ctx = block_instance.get("context", {})
    post_id = (ctx or {}).get("postId")
    if not post_id:
        return None
    return get_post_meta(int(post_id), str(key), "")


def register_block_bindings_post_meta_source() -> None:
    from ws_includes.block_bindings import register_block_bindings_source

    register_block_bindings_source(
        "core/post-meta",
        {
            "label": "Post Meta",
            "get_value_callback": get_post_meta_binding_value,
            "uses_context": ["postId", "postType"],
        },
    )
