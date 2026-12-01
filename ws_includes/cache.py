"""
Workshop Object Cache (`ws_includes/cache.py`).
Python equivalent of `wp-includes/cache.php` & `class-wp-object-cache.php`.
"""

from typing import Any


class WS_Object_Cache:
    def __init__(self) -> None:
        self._cache: dict[str, dict[str, Any]] = {}

    def get(self, key: str, group: str = "default") -> Any:
        return self._cache.get(group, {}).get(key, None)

    def set(self, key: str, data: Any, group: str = "default", expire: int = 0) -> bool:
        self._cache.setdefault(group, {})[key] = data
        return True

    def delete(self, key: str, group: str = "default") -> bool:
        if group in self._cache and key in self._cache[group]:
            del self._cache[group][key]
            return True
        return False

    def flush(self) -> bool:
        self._cache.clear()
        return True


_object_cache = WS_Object_Cache()
WP_Object_Cache = WS_Object_Cache


def wp_cache_get(key: str, group: str = "default") -> Any:
    return _object_cache.get(key, group)


def wp_cache_set(key: str, data: Any, group: str = "default", expire: int = 0) -> bool:
    return _object_cache.set(key, data, group, expire)


def wp_cache_delete(key: str, group: str = "default") -> bool:
    return _object_cache.delete(key, group)


def wp_cache_flush() -> bool:
    return _object_cache.flush()
