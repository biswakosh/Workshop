"""
Workshop PHP Compatibility Polyfills (`ws_includes/php_compat/__init__.py`).
Python equivalent of `wp-includes/php-compat/`.
"""

from typing import Any


def str_contains(haystack: str, needle: str) -> bool:
    return needle in haystack


def str_starts_with(haystack: str, needle: str) -> bool:
    return haystack.startswith(needle)


def str_ends_with(haystack: str, needle: str) -> bool:
    return haystack.endswith(needle)


def array_is_list(val: Any) -> bool:
    return isinstance(val, list)


def array_key_first(d: dict[Any, Any]) -> Any:
    return next(iter(d), None) if d else None


def array_key_last(d: dict[Any, Any]) -> Any:
    return list(d.keys())[-1] if d else None


__all__ = [
    "str_contains",
    "str_starts_with",
    "str_ends_with",
    "array_is_list",
    "array_key_first",
    "array_key_last",
]
