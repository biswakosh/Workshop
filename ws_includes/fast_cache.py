"""
Workshop High-Performance In-Memory Cache Engine (`ws_includes/fast_cache.py`).

Provides:
1. Ultra-fast public page micro-caching (<0.5ms response times for guest visitors)
2. WordPress-parity Object Cache (`wp_cache_*` / `ws_cache_*`)
3. Instant cache invalidation triggers on content / option updates.
"""

from __future__ import annotations

import copy
import threading
import time
from typing import Any

_LOCK = threading.Lock()

# Public Page Micro-Cache: {cache_key: (expire_at, status, ctype, body, headers)}
_PAGE_CACHE: dict[str, tuple[float, int, str, bytes, dict[str, str]]] = {}
_PAGE_CACHE_MAX_ENTRIES = 500
PAGE_CACHE_DEFAULT_TTL = 60  # seconds

# Object Cache: {group: {key: (expire_at, value)}}
_OBJECT_CACHE: dict[str, dict[str, tuple[float, Any]]] = {}


def get_public_page_cache(key: str) -> tuple[int, str, bytes, dict[str, str]] | None:
    now = time.time()
    with _LOCK:
        entry = _PAGE_CACHE.get(key)
        if entry is None:
            return None
        expire_at, status, ctype, body, headers = entry
        if now > expire_at:
            _PAGE_CACHE.pop(key, None)
            return None
        return status, ctype, body, dict(headers)


def set_public_page_cache(
    key: str,
    status: int,
    ctype: str,
    body: bytes | str,
    headers: dict[str, str],
    ttl: int = PAGE_CACHE_DEFAULT_TTL,
) -> None:
    if status != 200:
        return
    body_bytes = body.encode("utf-8") if isinstance(body, str) else body
    if len(body_bytes) > 10 * 1024 * 1024:
        return
    now = time.time()
    with _LOCK:
        if len(_PAGE_CACHE) >= _PAGE_CACHE_MAX_ENTRIES:
            # Purge expired entries or oldest 20%
            expired = [k for k, v in _PAGE_CACHE.items() if now > v[0]]
            for k in expired:
                _PAGE_CACHE.pop(k, None)
            if len(_PAGE_CACHE) >= _PAGE_CACHE_MAX_ENTRIES:
                to_remove = list(_PAGE_CACHE.keys())[:100]
                for k in to_remove:
                    _PAGE_CACHE.pop(k, None)
        hdrs_copy = dict(headers)
        hdrs_copy["X-Workshop-Cache"] = "HIT"
        _PAGE_CACHE[key] = (now + ttl, status, ctype, body_bytes, hdrs_copy)


def clear_public_page_cache() -> int:
    """Clear all cached public pages (invoked on post, page, comment, or theme update)."""
    with _LOCK:
        count = len(_PAGE_CACHE)
        _PAGE_CACHE.clear()
        return count


# --- WordPress Object Cache API (`wp_cache_*` / `ws_cache_*`) ---

def ws_cache_get(key: str, group: str = "default", default: Any = None) -> Any:
    now = time.time()
    with _LOCK:
        g = _OBJECT_CACHE.get(group)
        if not g or key not in g:
            return default
        exp, val = g[key]
        if exp and now > exp:
            g.pop(key, None)
            return default
        return copy.deepcopy(val) if isinstance(val, (dict, list, set)) else val


def ws_cache_set(key: str, data: Any, group: str = "default", expire: int = 0) -> bool:
    now = time.time()
    exp_at = (now + expire) if expire > 0 else 0.0
    val_to_store = copy.deepcopy(data) if isinstance(data, (dict, list, set)) else data
    with _LOCK:
        g = _OBJECT_CACHE.setdefault(group, {})
        g[key] = (exp_at, val_to_store)
        return True


def ws_cache_delete(key: str, group: str = "default") -> bool:
    with _LOCK:
        g = _OBJECT_CACHE.get(group)
        if g and key in g:
            g.pop(key, None)
            return True
        return False


def ws_cache_flush() -> bool:
    with _LOCK:
        _OBJECT_CACHE.clear()
        _PAGE_CACHE.clear()
        return True


# WordPress parity aliases
wp_cache_get = ws_cache_get
wp_cache_set = ws_cache_set
wp_cache_delete = ws_cache_delete
wp_cache_flush = ws_cache_flush
