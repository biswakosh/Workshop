"""
Workshop Customize Nav Menus (`ws_includes/class_ws_customize_nav_menus.py`).
Python equivalent of `wp-includes/class-wp-customize-nav-menus.php`.
"""

from typing import Any


class WS_Customize_Nav_Menus:
    """Manages Customizer navigation menu sections and settings."""

    def __init__(self, manager: Any = None) -> None:
        self.manager = manager

    def register_settings(self) -> None:
        if self.manager:
            self.manager.add_panel("nav_menus", {"title": "Menus"})


WP_Customize_Nav_Menus = WS_Customize_Nav_Menus
