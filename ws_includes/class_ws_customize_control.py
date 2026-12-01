"""
Workshop Customize Control (`ws_includes/class_ws_customize_control.py`).
Python equivalent of `wp-includes/class-wp-customize-control.php`.
"""

from typing import Any
from ws_includes.formatting import esc_attr, esc_html


class WS_Customize_Control:
    """Represents a Theme Customizer UI control."""

    def __init__(self, manager: Any, id: str, args: dict[str, Any] | None = None) -> None:
        self.manager = manager
        self.id = id
        opts = args or {}
        self.label = str(opts.get("label", id))
        self.section = str(opts.get("section", ""))
        self.type = str(opts.get("type", "text"))

    def render_content(self) -> str:
        return f'<label><span>{esc_html(self.label)}</span><input type="{esc_attr(self.type)}" data-customize-setting-link="{esc_attr(self.id)}" /></label>'


WP_Customize_Control = WS_Customize_Control
