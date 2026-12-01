"""
Workshop Customize Widgets (`ws_includes/class_ws_customize_widgets.py`).
Python equivalent of `wp-includes/class-wp-customize-widgets.php`.
"""

from typing import Any


class WS_Customize_Widgets:
    """Manages Customizer widget areas and controls."""

    def __init__(self, manager: Any = None) -> None:
        self.manager = manager

    def register_settings(self) -> None:
        if self.manager:
            self.manager.add_panel("widgets", {"title": "Widgets"})


WP_Customize_Widgets = WS_Customize_Widgets
