"""
Workshop Customize Package (`ws_includes/customize/__init__.py`).
Python equivalent of `wp-includes/customize/`.
"""

from ws_includes.customize.class_ws_customize_manager import WP_Customize_Manager, WS_Customize_Manager

__all__ = ["WS_Customize_Manager", "WP_Customize_Manager"]
