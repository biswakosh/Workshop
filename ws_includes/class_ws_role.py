"""
Workshop Role Class (`ws_includes/class_ws_role.py`).
Python equivalent of `wp-includes/class-wp-role.php`.
"""

from ws_includes.capabilities import WS_Role

WP_Role = WS_Role
__all__ = ["WS_Role", "WP_Role"]
