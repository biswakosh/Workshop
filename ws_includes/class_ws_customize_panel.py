"""
Workshop Customize Panel (`ws_includes/class_ws_customize_panel.py`).
Python equivalent of `wp-includes/class-wp-customize-panel.php`.
"""

from typing import Any


class WS_Customize_Panel:
    """Represents a Theme Customizer panel grouping sections."""

    def __init__(self, manager: Any, id: str, args: dict[str, Any] | None = None) -> None:
        self.manager = manager
        self.id = id
        opts = args or {}
        self.title = str(opts.get("title", id))
        self.priority = int(opts.get("priority", 160))
        self.description = str(opts.get("description", ""))


WP_Customize_Panel = WS_Customize_Panel
