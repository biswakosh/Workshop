"""
Workshop HTTP Client Class (`ws_includes/class_ws_http.py`).
Python equivalent of `wp-includes/class-wp-http.php`.
"""

from typing import Any
from ws_includes.http import wp_remote_request


class WS_Http:
    """Core HTTP API client managing remote requests."""

    def request(self, url: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        return wp_remote_request(url, args)

    def get(self, url: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        opts = dict(args or {})
        opts["method"] = "GET"
        return self.request(url, opts)

    def post(self, url: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        opts = dict(args or {})
        opts["method"] = "POST"
        return self.request(url, opts)

    def head(self, url: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        opts = dict(args or {})
        opts["method"] = "HEAD"
        return self.request(url, opts)


WP_Http = WS_Http
