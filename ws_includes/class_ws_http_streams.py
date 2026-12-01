"""
Workshop HTTP Streams Transport (`ws_includes/class_ws_http_streams.py`).
Python equivalent of `wp-includes/class-wp-http-streams.php`.
"""

from typing import Any
from ws_includes.http import wp_remote_request


class WS_Http_Streams:
    """HTTP transport stream fallback backed by urllib."""

    def request(self, url: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        return wp_remote_request(url, args)

    @staticmethod
    def test(args: dict[str, Any] | None = None) -> bool:
        return True


WP_Http_Streams = WS_Http_Streams
