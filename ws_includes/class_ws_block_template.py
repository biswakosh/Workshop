"""
Workshop Block Template Class (`ws_includes/class_ws_block_template.py`).
Python equivalent of `wp-includes/class-wp-block-template.php`.
"""

from typing import Any


class WS_Block_Template:
    """Class representing a Full Site Editing block template or template part."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        raw = data or {}
        self.id: str = str(raw.get("id", ""))
        self.theme: str = str(raw.get("theme", ""))
        self.slug: str = str(raw.get("slug", ""))
        self.title: str = str(raw.get("title", self.slug.title()))
        self.description: str = str(raw.get("description", ""))
        self.content: str = str(raw.get("content", ""))
        self.type: str = str(raw.get("type", "wp_template"))
        self.source: str = str(raw.get("source", "theme"))
        self.origin: str | None = raw.get("origin")
        self.area: str | None = raw.get("area")
        self.status: str = str(raw.get("status", "publish"))
        self.has_theme_file: bool = bool(raw.get("has_theme_file", True))


WP_Block_Template = WS_Block_Template
