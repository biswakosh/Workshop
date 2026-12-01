"""
Workshop Customize Manager Top-Level Loader (`ws_includes/class_ws_customize_manager.py`).
Python equivalent of `wp-includes/class-wp-customize-manager.php`.
"""

from ws_includes.customize.class_ws_customize_manager import WP_Customize_Manager, WS_Customize_Manager

__all__ = ["WS_Customize_Manager", "WP_Customize_Manager"]
