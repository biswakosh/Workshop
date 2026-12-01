"""
Pattern Overrides Block Bindings Source (`ws_includes/block_bindings/pattern_overrides.py`).
Python equivalent of `wp-includes/block-bindings/pattern-overrides.php`.
"""

from typing import Any


def get_pattern_overrides_value(source_args: dict[str, Any], block_instance: Any, attribute_name: str) -> Any:
    attrs = getattr(block_instance, "attributes", None)
    if attrs is None and isinstance(block_instance, dict):
        attrs = block_instance.get("attrs", {})
    meta_name = (attrs or {}).get("metadata", {}).get("name")
    if not meta_name:
        return None
    ctx = getattr(block_instance, "context", None)
    if ctx is None and isinstance(block_instance, dict):
        ctx = block_instance.get("context", {})
    overrides = (ctx or {}).get("pattern/overrides", {})
    return overrides.get(meta_name, {}).get(attribute_name)


def register_block_bindings_pattern_overrides_source() -> None:
    from ws_includes.block_bindings import register_block_bindings_source

    register_block_bindings_source(
        "core/pattern-overrides",
        {
            "label": "Pattern Overrides",
            "get_value_callback": get_pattern_overrides_value,
            "uses_context": ["pattern/overrides"],
        },
    )
