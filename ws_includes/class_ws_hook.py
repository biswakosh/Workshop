"""
Workshop Hook Container (`ws_includes/class_ws_hook.py`).
Python equivalent of `wp-includes/class-wp-hook.php`.
"""

from collections import defaultdict
from typing import Any, Callable


class WS_Hook:
    """Core class used to implement action and filter hook functionality."""

    def __init__(self) -> None:
        self.callbacks: dict[int, list[Callable]] = defaultdict(list)

    def add_filter(self, tag: str, function_to_add: Callable, priority: int = 10, accepted_args: int = 1) -> None:
        if function_to_add not in self.callbacks[priority]:
            self.callbacks[priority].append(function_to_add)

    def has_filter(self, tag: str = "", function_to_check: Callable | None = None) -> bool | int:
        if function_to_check is None:
            return any(bool(v) for v in self.callbacks.values())
        for priority, funcs in sorted(self.callbacks.items()):
            if function_to_check in funcs:
                return priority
        return False

    def remove_filter(self, tag: str, function_to_remove: Callable, priority: int = 10) -> bool:
        if priority in self.callbacks and function_to_remove in self.callbacks[priority]:
            self.callbacks[priority].remove(function_to_remove)
            if not self.callbacks[priority]:
                del self.callbacks[priority]
            return True
        return False

    def remove_all_filters(self, priority: int | None = None) -> None:
        if priority is None:
            self.callbacks.clear()
        elif priority in self.callbacks:
            del self.callbacks[priority]

    def apply_filters(self, value: Any, args: tuple[Any, ...] = ()) -> Any:
        for priority in sorted(self.callbacks.keys()):
            for cb in list(self.callbacks[priority]):
                value = cb(value, *args)
        return value

    def do_action(self, args: tuple[Any, ...] = ()) -> None:
        for priority in sorted(self.callbacks.keys()):
            for cb in list(self.callbacks[priority]):
                cb(*args)


WP_Hook = WS_Hook
