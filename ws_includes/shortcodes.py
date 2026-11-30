"""
Workshop Shortcodes APIs (`ws_includes/shortcodes.py`).
Python equivalent of WordPress `wp-includes/shortcodes.php`.
"""

import re
from typing import Any, Callable
from ws_includes.hooks import add_shortcode as _add_shortcode, do_shortcode as _do_shortcode, registry


def add_shortcode(tag: str, callback: Callable[..., str]) -> None:
    """Add a new shortcode."""
    _add_shortcode(tag, callback)


def remove_shortcode(tag: str) -> None:
    """Remove a registered shortcode."""
    if tag in registry.shortcodes:
        del registry.shortcodes[tag]


def remove_all_shortcodes() -> None:
    """Clear all registered shortcodes."""
    registry.shortcodes.clear()


def shortcode_exists(tag: str) -> bool:
    """Check if a shortcode exists."""
    return tag in registry.shortcodes


def has_shortcode(content: str, tag: str) -> bool:
    """Check if content contains the specified shortcode."""
    if not tag or not content:
        return False
    return f"[{tag}" in content


def do_shortcode(content: str, ignore_html: bool = False) -> str:
    """Search content for shortcodes and filter shortcodes through their hooks."""
    return _do_shortcode(content)


def strip_shortcodes(content: str) -> str:
    """Strip all shortcode tags from given content."""
    if not content:
        return ""
    return re.sub(r"\[[a-zA-Z0-9_\-]+(?:\s+[^\]]+)?\](?:.*?\[\/[a-zA-Z0-9_\-]+\])?", "", content, flags=re.DOTALL)


def shortcode_atts(pairs: dict[str, Any], atts: dict[str, Any] | str, shortcode: str = "") -> dict[str, Any]:
    """Combine user attributes with known attributes and fill in defaults."""
    out = dict(pairs)
    if isinstance(atts, dict):
        for k, v in atts.items():
            if k in out:
                out[k] = v
    return out
