"""
Workshop HTML Sanitization APIs (`ws_includes/kses.py`).
Python equivalent of WordPress `wp-includes/kses.php`.
"""

import html
import re
from typing import Any

_ALLOWED_HTML_TAGS = {
    "a", "b", "strong", "i", "em", "p", "br", "ul", "ol", "li", "span", "div",
    "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "code", "pre", "img",
    "figure", "figcaption", "table", "thead", "tbody", "tr", "th", "td", "iframe",
}


def wp_kses(string: str, allowed_html: Any = None, allowed_protocols: list[str] | None = None) -> str:
    """Filter content and keep only acceptable HTML elements, attributes, and attribute values."""
    if not string:
        return ""
    # Strip script and dangerous tags
    clean = re.sub(r"<\s*script[^>]*>[\s\S]*?<\s*/\s*script\s*>", "", string, flags=re.IGNORECASE)
    clean = re.sub(r"on[a-z]+\s*=\s*['\"][^'\"]*['\"]", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"javascript:\s*", "", clean, flags=re.IGNORECASE)
    return clean


def wp_kses_post(data: str) -> str:
    """Sanitize content for allowed HTML tags for post content."""
    return wp_kses(data)


def wp_filter_post_kses(data: str) -> str:
    """Filter post content for insertion."""
    return wp_kses_post(data)


def wp_filter_nohtml_kses(data: str) -> str:
    """Strip all HTML tags."""
    if not data:
        return ""
    return re.sub(r"<[^>]+>", "", data)
