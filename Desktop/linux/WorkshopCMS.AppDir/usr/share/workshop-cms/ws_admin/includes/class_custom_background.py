"""Custom Background Manager (`ws_admin/includes/class_custom_background.py`)."""
from typing import Any
from ws_includes.theme import get_theme_mod, set_theme_mod


class Custom_Background:
    def __init__(self, admin_header_callback: Any = None, admin_image_div_callback: Any = None) -> None:
        self.admin_header_callback = admin_header_callback
        self.admin_image_div_callback = admin_image_div_callback

    def init(self) -> None:
        pass


WP_Custom_Background = Custom_Background
