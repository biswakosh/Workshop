"""
Workshop Admin Bar Class (`ws_includes/class_ws_admin_bar.py`).
Python equivalent of `wp-includes/class-wp-admin-bar.php`.
"""

from ws_includes.admin_bar import WS_Admin_Bar

WP_Admin_Bar = WS_Admin_Bar
__all__ = ["WS_Admin_Bar", "WP_Admin_Bar"]
