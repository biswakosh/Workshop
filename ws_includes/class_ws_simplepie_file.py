"""
Workshop SimplePie File Fetcher (`ws_includes/class_ws_simplepie_file.py`).
Python equivalent of `wp-includes/class-wp-simplepie-file.php`.
"""

from ws_includes.http import wp_remote_get, wp_remote_retrieve_body, wp_remote_retrieve_response_code


class WS_SimplePie_File:
    """Fetches remote RSS/Atom feeds via Workshop HTTP API."""

    def __init__(self, url: str, timeout: int = 10) -> None:
        self.url = url
        resp = wp_remote_get(url, {"timeout": timeout})
        self.status_code = wp_remote_retrieve_response_code(resp)
        self.body = wp_remote_retrieve_body(resp)
        self.success = 200 <= self.status_code < 400


WP_SimplePie_File = WS_SimplePie_File
