"""
Workshop Post Query Class (`ws_includes/class_ws_query.py`).
Python equivalent of `wp-includes/class-wp-query.php`.
"""

from ws_includes.query import WS_Query

WP_Query = WS_Query
__all__ = ["WS_Query", "WP_Query"]
