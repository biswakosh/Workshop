"""
Workshop Cache Compatibility Polyfills (`ws_includes/cache_compat.py`).
Python equivalent of `wp-includes/cache-compat.php`.
"""

from typing import Any
from ws_includes.cache import wp_cache_delete, wp_cache_get, wp_cache_set


def wp_cache_get_multiple(keys: list[str], group: str = "") -> dict[str, Any]:
    return {k: wp_cache_get(k, group) for k in keys}


def wp_cache_set_multiple(data: dict[str, Any], group: str = "", expire: int = 0) -> dict[str, bool]:
    return {k: wp_cache_set(k, v, group, expire) for k, v in data.items()}


def wp_cache_delete_multiple(keys: list[str], group: str = "") -> dict[str, bool]:
    return {k: wp_cache_delete(k, group) for k in keys}
