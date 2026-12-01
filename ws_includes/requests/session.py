"""
Workshop Requests Session & Response (`ws_includes/requests/session.py`).
Python equivalent of `wp-includes/Requests/src/Session.php`.
"""

from typing import Any
from ws_includes.http import wp_remote_request


class WS_Requests_Session:
    """Stateful HTTP transport session for Workshop outbound APIs."""

    def __init__(self, base_url: str = "", headers: dict[str, str] | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = dict(headers or {})

    def request(self, url: str, method: str = "GET", data: Any = None, headers: dict[str, str] | None = None) -> Any:
        target = f"{self.base_url}/{url.lstrip('/')}" if self.base_url and not url.startswith("http") else url
        merged = {**self.headers, **(headers or {})}
        return wp_remote_request(target, {"method": method, "body": data, "headers": merged})

    def get(self, url: str, headers: dict[str, str] | None = None) -> Any:
        return self.request(url, "GET", headers=headers)

    def post(self, url: str, data: Any = None, headers: dict[str, str] | None = None) -> Any:
        return self.request(url, "POST", data=data, headers=headers)
