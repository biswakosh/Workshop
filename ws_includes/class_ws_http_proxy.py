"""
Workshop HTTP Proxy Configuration (`ws_includes/class_ws_http_proxy.py`).
Python equivalent of `wp-includes/class-wp-http-proxy.php`.
"""

import os
from urllib.parse import urlparse


class WS_HTTP_Proxy:
    """Handles HTTP proxy settings from environment or configuration."""

    def is_enabled(self) -> bool:
        return bool(os.environ.get("HTTP_PROXY") or os.environ.get("HTTPS_PROXY"))

    def host(self) -> str:
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""
        return urlparse(proxy).hostname or ""

    def port(self) -> int | None:
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""
        return urlparse(proxy).port


WP_HTTP_Proxy = WS_HTTP_Proxy
