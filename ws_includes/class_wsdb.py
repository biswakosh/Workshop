"""
Workshop Database Access Abstraction (`ws_includes/class_wsdb.py`).
Python equivalent of `wp-includes/class-wpdb.php`.
"""

from ws_includes.db import WSDB, get_connection, init_schema, wsdb

wpdb = WSDB
__all__ = ["WSDB", "wpdb", "wsdb", "get_connection", "init_schema"]
