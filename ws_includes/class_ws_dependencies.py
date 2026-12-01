"""
Workshop Dependencies Base Class (`ws_includes/class_ws_dependencies.py`).
Python equivalent of `wp-includes/class-wp-dependencies.php` & `class.wp-dependencies.php`.
"""

from typing import Any
from ws_includes.class_ws_dependency import _WS_Dependency


class WS_Dependencies:
    """Base dependency queue manager for scripts and stylesheets."""

    def __init__(self) -> None:
        self.registered: dict[str, _WS_Dependency] = {}
        self.queue: list[str] = []
        self.done: list[str] = []

    def add(self, handle: str, src: str | bool, deps: list[str] | None = None, ver: str | bool = False, args: Any = None) -> bool:
        self.registered[handle] = _WS_Dependency(handle, src, deps, ver, args)
        return True

    def remove(self, handle: str) -> None:
        self.registered.pop(handle, None)

    def enqueue(self, handle: str) -> None:
        if handle not in self.queue:
            self.queue.append(handle)

    def dequeue(self, handle: str) -> None:
        if handle in self.queue:
            self.queue.remove(handle)

    def query(self, handle: str, list_name: str = "registered") -> Any:
        if list_name == "registered":
            return self.registered.get(handle)
        if list_name == "queue":
            return handle in self.queue
        if list_name == "done":
            return handle in self.done
        return False


WP_Dependencies = WS_Dependencies
