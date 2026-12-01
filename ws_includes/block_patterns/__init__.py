"""
Workshop Block Patterns Package (`ws_includes/block_patterns/__init__.py`).
Python equivalent of `wp-includes/block-patterns.php` and `wp-includes/block-patterns/`.
"""

from typing import Any
from ws_includes.block_patterns.core_patterns import CORE_PATTERNS

_registered_patterns: dict[str, dict[str, Any]] = dict(CORE_PATTERNS)
_registered_pattern_categories: dict[str, dict[str, Any]] = {
    "featured": {"label": "Featured"},
    "posts": {"label": "Posts"},
    "text": {"label": "Text"},
    "gallery": {"label": "Gallery"},
    "call-to-action": {"label": "Call to Action"},
    "banner": {"label": "Banner"},
    "headers": {"label": "Headers"},
    "footers": {"label": "Footers"},
}


def register_block_pattern(pattern_name: str, pattern_properties: dict[str, Any]) -> None:
    """Register a new block pattern."""
    _registered_patterns[pattern_name] = dict(pattern_properties)


def unregister_block_pattern(pattern_name: str) -> None:
    """Unregister a block pattern."""
    if pattern_name in _registered_patterns:
        del _registered_patterns[pattern_name]


def register_block_pattern_category(category_name: str, category_properties: dict[str, Any]) -> None:
    """Register a new pattern category."""
    _registered_pattern_categories[category_name] = dict(category_properties)


def get_all_registered_block_patterns() -> list[dict[str, Any]]:
    """Retrieve all registered block patterns."""
    return [{"name": k, **v} for k, v in _registered_patterns.items()]
