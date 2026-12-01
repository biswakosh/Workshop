"""
Workshop Database Loader (`ws_includes/ws_db.py`).
Python equivalent of `wp-includes/wp-db.php`.
"""

from ws_includes.class_wsdb import WSDB, get_connection, init_schema, wpdb, wsdb

__all__ = ["WSDB", "wpdb", "wsdb", "get_connection", "init_schema"]
