"""
Workshop Roles Registry Class (`ws_includes/class_ws_roles.py`).
Python equivalent of `wp-includes/class-wp-roles.php`.
"""

from ws_includes.capabilities import WS_Roles

WP_Roles = WS_Roles
__all__ = ["WS_Roles", "WP_Roles"]
