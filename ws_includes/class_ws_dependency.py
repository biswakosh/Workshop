"""
Workshop Dependency Item (`ws_includes/class_ws_dependency.py`).
Python equivalent of `wp-includes/class-wp-dependency.php`.
"""

from typing import Any


class _WS_Dependency:
    """Represents a registered script or stylesheet asset dependency."""

    def __init__(
        self,
        handle: str,
        src: str | bool = False,
        deps: list[str] | None = None,
        ver: str | bool = False,
        args: Any = None,
    ) -> None:
        self.handle = handle
        self.src = src
        self.deps = list(deps or [])
        self.ver = ver
        self.args = args
        self.extra: dict[str, Any] = {}

    def add_data(self, name: str, data: Any) -> bool:
        self.extra[name] = data
        return True


_WP_Dependency = _WS_Dependency
