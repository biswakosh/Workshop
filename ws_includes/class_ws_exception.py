"""
Workshop Exception Class (`ws_includes/class_ws_exception.py`).
Python equivalent of `wp-includes/class-wp-exception.php`.
"""


class WS_Exception(Exception):
    """Base exception class for Workshop core."""
    pass


WP_Exception = WS_Exception
