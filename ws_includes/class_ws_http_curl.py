"""
Workshop HTTP Transports & Encoding (`ws_includes/class_ws_http_curl.py`).
Python equivalent of `wp-includes/class-wp-http-curl.php`.
"""

from typing import Any
from ws_includes.http import wp_remote_request


class WS_Http_Curl:
    """HTTP transport backed by Python urllib/requests."""

    def request(self, url: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        return wp_remote_request(url, args)

    @staticmethod
    def test(args: dict[str, Any] | None = None) -> bool:
        return True


WP_Http_Curl = WS_Http_Curl
