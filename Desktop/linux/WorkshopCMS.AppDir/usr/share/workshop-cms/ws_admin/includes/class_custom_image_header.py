"""Custom Image Header Manager (`ws_admin/includes/class_custom_image_header.py`)."""
from typing import Any


class Custom_Image_Header:
    def __init__(self, admin_header_callback: Any = None, admin_image_div_callback: Any = None) -> None:
        self.admin_header_callback = admin_header_callback
        self.admin_image_div_callback = admin_image_div_callback

    def init(self) -> None:
        pass


WP_Custom_Image_Header = Custom_Image_Header
