"""
Workshop Feed Cache (`ws_includes/class_ws_feed_cache.py`).
Python equivalent of `wp-includes/class-wp-feed-cache.php`.
"""

from ws_includes.class_ws_feed_cache_transient import WS_Feed_Cache_Transient


class WS_Feed_Cache:
    """Feed cache factory creating transient cache instances."""

    def create(self, location: str, filename: str, extension: str = "spc") -> WS_Feed_Cache_Transient:
        return WS_Feed_Cache_Transient(location, filename, extension)


WP_Feed_Cache = WS_Feed_Cache
