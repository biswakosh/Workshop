"""
Workshop Plugin and Hook APIs (`ws_includes/plugin.py`).
Python equivalent of WordPress `wp-includes/plugin.php`.
"""

from typing import Any, Callable
from ws_includes.hooks import (
    add_action as _add_action,
    add_filter as _add_filter,
    apply_filters as _apply_filters,
    do_action as _do_action,
    has_action as _has_action,
    has_filter as _has_filter,
    registry,
    remove_action as _remove_action,
    remove_filter as _remove_filter,
)


def add_filter(tag: str, callback: Callable[..., Any], priority: int = 10, accepted_args: int = 1) -> bool:
    """Hook a function or method to a specific filter action."""
    _add_filter(tag, callback, priority)
    return True


def apply_filters(tag: str, value: Any, *args: Any) -> Any:
    """Call the functions added to a filter hook."""
    return _apply_filters(tag, value, *args)


def apply_filters_ref_array(tag: str, args: list[Any]) -> Any:
    """Execute filter with arguments provided as an array."""
    if not args:
        return _apply_filters(tag, None)
    return _apply_filters(tag, args[0], *args[1:])


def has_filter(tag: str, callback: Callable[..., Any] | None = None) -> bool | int:
    """Check if any filter has been registered for a hook."""
    return _has_filter(tag, callback)


def remove_filter(tag: str, callback: Callable[..., Any], priority: int = 10) -> bool:
    """Remove a function from a specified filter hook."""
    _remove_filter(tag, callback)
    return True


def remove_all_filters(tag: str, priority: int | None = None) -> bool:
    """Remove all functions from a specified filter hook."""
    if tag in registry.filters:
        registry.filters[tag] = []
    return True


def add_action(tag: str, callback: Callable[..., Any], priority: int = 10, accepted_args: int = 1) -> bool:
    """Hook a function on to a specific action."""
    _add_action(tag, callback, priority)
    return True


def do_action(tag: str, *args: Any) -> list[Any]:
    """Execute functions hooked on a specific action hook."""
    return _do_action(tag, *args)


def do_action_ref_array(tag: str, args: list[Any]) -> list[Any]:
    """Execute functions hooked on a specific action hook with array arguments."""
    return _do_action(tag, *args)


def has_action(tag: str, callback: Callable[..., Any] | None = None) -> bool | int:
    """Check if any action has been registered for a hook."""
    return _has_action(tag, callback)


def remove_action(tag: str, callback: Callable[..., Any], priority: int = 10) -> bool:
    """Remove a function from a specified action hook."""
    _remove_action(tag, callback)
    return True


def remove_all_actions(tag: str, priority: int | None = None) -> bool:
    """Remove all functions from a specified action hook."""
    if tag in registry.actions:
        registry.actions[tag] = []
    return True


def did_action(tag: str) -> int:
    """Retrieve the number of times an action has been fired."""
    return len(registry.actions.get(tag, []))


def current_action() -> str:
    """Retrieve the name of the current action hook."""
    return ""


def current_filter() -> str:
    """Retrieve the name of the current filter hook."""
    return ""
