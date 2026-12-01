"""
Workshop HTTP Requests Hooks & Response (`ws_includes/class_ws_http_requests_hooks.py`).
Python equivalent of `wp-includes/class-wp-http-requests-hooks.php`.
"""

from typing import Any, Callable
from ws_includes.hooks import do_action


class WS_HTTP_Requests_Hooks:
    """Dispatches Requests library hooks to Workshop actions."""

    def __init__(self, url: str = "", request: dict[str, Any] | None = None) -> None:
        self.url = url
        self.request = dict(request or {})
        self.hooks: dict[str, list[Callable]] = {}

    def register(self, hook: str, callback: Callable) -> None:
        self.hooks.setdefault(hook, []).append(callback)

    def dispatch(self, hook: str, parameters: list[Any] | None = None) -> bool:
        params = parameters or []
        for cb in self.hooks.get(hook, []):
            cb(*params)
        do_action("requests-" + hook, *params, self.request, self.url)
        return True


WP_HTTP_Requests_Hooks = WS_HTTP_Requests_Hooks
