"""
Workshop Object Cache Class (`ws_includes/class_ws_object_cache.py`).
Python equivalent of `wp-includes/class-wp-object-cache.php`.
"""

from ws_includes.cache import WS_Object_Cache

WP_Object_Cache = WS_Object_Cache
__all__ = ["WS_Object_Cache", "WP_Object_Cache"]
