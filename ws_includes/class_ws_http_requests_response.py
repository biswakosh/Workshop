"""
Workshop HTTP Requests Response Wrapper (`ws_includes/class_ws_http_requests_response.py`).
Python equivalent of `wp-includes/class-wp-http-requests-response.php`.
"""

from typing import Any
from ws_includes.class_ws_http_response import WS_HTTP_Response


class WS_HTTP_Requests_Response(WS_HTTP_Response):
    """Wraps a Requests response object into standard Workshop HTTP response format."""

    def __init__(self, response: dict[str, Any] | None = None, filename: str = "") -> None:
        raw = response or {}
        resp_meta = raw.get("response", {})
        super().__init__(
            data=raw.get("body", ""),
            status=int(resp_meta.get("code", 200)),
            headers=raw.get("headers", {}),
        )
        self.filename = filename

    def to_array(self) -> dict[str, Any]:
        return {
            "headers": self.headers,
            "body": self.data,
            "response": {"code": self.status, "message": "OK" if self.status < 400 else "Error"},
            "cookies": [],
            "filename": self.filename,
        }


WP_HTTP_Requests_Response = WS_HTTP_Requests_Response
