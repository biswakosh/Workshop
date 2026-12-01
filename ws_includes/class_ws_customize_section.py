"""
Workshop Customize Section (`ws_includes/class_ws_customize_section.py`).
Python equivalent of `wp-includes/class-wp-customize-section.php`.
"""

from typing import Any


class WS_Customize_Section:
    """Represents a Theme Customizer section grouping controls."""

    def __init__(self, manager: Any, id: str, args: dict[str, Any] | None = None) -> None:
        self.manager = manager
        self.id = id
        opts = args or {}
        self.title = str(opts.get("title", id))
        self.panel = str(opts.get("panel", ""))
        self.priority = int(opts.get("priority", 160))


WP_Customize_Section = WS_Customize_Section
