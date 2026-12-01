"""
Workshop HTTP IXR Client (`ws_includes/class_ws_http_ixr_client.py`).
Python equivalent of `wp-includes/class-wp-http-ixr-client.php`.
"""

import xmlrpc.client
from typing import Any


class WS_HTTP_IXR_Client:
    """XML-RPC client using Python xmlrpc/HTTP."""

    def __init__(self, server: str, path: str = "/", port: int = 80, timeout: int = 15) -> None:
        scheme = "https" if port == 443 else "http"
        self.url = server if server.startswith("http") else f"{scheme}://{server}:{port}{path}"
        self.error: str | None = None
        self.response: Any = None

    def query(self, method: str, *args: Any) -> bool:
        try:
            proxy = xmlrpc.client.ServerProxy(self.url)
            fn = getattr(proxy, method)
            self.response = fn(*args)
            return True
        except Exception as exc:
            self.error = str(exc)
            return False


WP_HTTP_IXR_Client = WS_HTTP_IXR_Client
