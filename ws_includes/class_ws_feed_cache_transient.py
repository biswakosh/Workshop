"""
Workshop Feed Cache Transient (`ws_includes/class_ws_feed_cache_transient.py`).
Python equivalent of `wp-includes/class-wp-feed-cache-transient.php`.
"""

from typing import Any
from ws_includes.cache import wp_cache_get, wp_cache_set, wp_cache_delete


class WS_Feed_Cache_Transient:
    """Caches parsed feeds using Workshop object/option cache."""

    def __init__(self, location: str, filename: str, extension: str = "spc") -> None:
        self.name = f"feed_{filename}_{extension}"

    def save(self, data: Any) -> bool:
        return wp_cache_set(self.name, data, "feeds", 43200)

    def load(self) -> Any:
        return wp_cache_get(self.name, "feeds")

    def unlink(self) -> bool:
        return wp_cache_delete(self.name, "feeds")


WP_Feed_Cache_Transient = WS_Feed_Cache_Transient
