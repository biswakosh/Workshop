"""
Workshop Compatibility Polyfills (`ws_includes/compat.py`).
Python equivalent of `wp-includes/compat.php`.
"""

from ws_includes.php_compat import (
    array_is_list,
    array_key_first,
    array_key_last,
    str_contains,
    str_ends_with,
    str_starts_with,
)


def mb_substr(string: str, start: int, length: int | None = None) -> str:
    return string[start:] if length is None else string[start : start + length]


def mb_strlen(string: str) -> int:
    return len(string)


__all__ = [
    "str_contains",
    "str_starts_with",
    "str_ends_with",
    "array_is_list",
    "array_key_first",
    "array_key_last",
    "mb_substr",
    "mb_strlen",
]
