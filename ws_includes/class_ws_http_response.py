"""
Workshop HTTP Response & Requests Classes (`ws_includes/class_ws_http_response.py`).
Python equivalent of `wp-includes/class-wp-http-response.php`.
"""

from typing import Any


class WS_HTTP_Response:
    """Core class used to prepare HTTP responses."""

    def __init__(self, data: Any = None, status: int = 200, headers: dict[str, str] | None = None) -> None:
        self.data = data
        self.status = int(status)
        self.headers = dict(headers or {})

    def get_data(self) -> Any:
        return self.data

    def set_data(self, data: Any) -> None:
        self.data = data

    def get_status(self) -> int:
        return self.status

    def set_status(self, code: int) -> None:
        self.status = int(code)

    def get_headers(self) -> dict[str, str]:
        return dict(self.headers)

    def header(self, key: str, value: str, replace: bool = True) -> None:
        if replace or key not in self.headers:
            self.headers[key] = value


WP_HTTP_Response = WS_HTTP_Response
