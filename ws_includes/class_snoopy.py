"""
Workshop Legacy Snoopy HTTP Client (`ws_includes/class_snoopy.py`).
Python equivalent of `wp-includes/class-snoopy.php` (deprecated compatibility).
"""

from ws_includes.http import wp_remote_get, wp_remote_post


class Snoopy:
    """Deprecated HTTP client wrapper delegating to ws_includes.http."""

    def __init__(self) -> None:
        self.status = 0
        self.results = ""
        self.headers: dict[str, str] = {}

    def fetch(self, uri: str) -> bool:
        resp = wp_remote_get(uri)
        if "response" in resp:
            self.status = int(resp["response"].get("code", 0))
            self.results = str(resp.get("body", ""))
            self.headers = dict(resp.get("headers", {}))
            return self.status < 400
        return False

    def submit(self, uri: str, formvars: dict | None = None) -> bool:
        resp = wp_remote_post(uri, {"body": formvars or {}})
        if "response" in resp:
            self.status = int(resp["response"].get("code", 0))
            self.results = str(resp.get("body", ""))
            return self.status < 400
        return False
