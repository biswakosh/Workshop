"""
Workshop Deprecated Registration Helpers (`ws_includes/registration.py`).
Python equivalent of `wp-includes/registration.php`.
"""

from ws_includes.user import wp_create_user, wp_delete_user, wp_update_user

__all__ = ["wp_create_user", "wp_update_user", "wp_delete_user"]
