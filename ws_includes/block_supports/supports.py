"""
Workshop Block Supports (`ws_includes/block_supports/supports.py`).
Python equivalent of `wp-includes/block-supports/` (`align`, `color`, `layout`, `spacing`, `typography`, `border`).
"""

from typing import Any
from ws_includes.style_engine import ws_style_engine_get_styles


def apply_block_supports(block_attrs: dict[str, Any]) -> dict[str, str]:
    """Compute CSS classes and inline style string from block attributes."""
    classes: list[str] = []
    if block_attrs.get("align"):
        classes.append(f"align{block_attrs['align']}")
    if block_attrs.get("className"):
        classes.append(str(block_attrs["className"]))
    style_obj = block_attrs.get("style", {})
    compiled = ws_style_engine_get_styles(style_obj if isinstance(style_obj, dict) else {})
    return {
        "class": " ".join(c for c in classes if c),
        "style": compiled.get("css", ""),
    }
