"""
Workshop HTTP Cookie (`ws_includes/class_ws_http_cookie.py`).
Python equivalent of `wp-includes/class-wp-http-cookie.php`.
"""

from typing import Any


class WS_Http_Cookie:
    """Internal representation of an HTTP cookie."""

    def __init__(self, data: str | dict[str, Any], requested_url: str = "") -> None:
        if isinstance(data, dict):
            self.name = str(data.get("name", ""))
            self.value = str(data.get("value", ""))
            self.expires = data.get("expires")
            self.path = str(data.get("path", "/"))
            self.domain = str(data.get("domain", ""))
        else:
            parts = [p.strip() for p in str(data).split(";")]
            kv = parts[0].split("=", 1) if parts else ["", ""]
            self.name = kv[0]
            self.value = kv[1] if len(kv) > 1 else ""
            self.expires = None
            self.path = "/"
            self.domain = ""

    def getHeaderValue(self) -> str:
        return f"{self.name}={self.value}"


WP_Http_Cookie = WS_Http_Cookie
