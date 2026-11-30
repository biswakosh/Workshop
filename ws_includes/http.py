"""
Workshop HTTP APIs (`ws_includes/http.py`).
Python equivalent of WordPress `wp-includes/http.php`.
"""

import json
from typing import Any
import urllib.request
import urllib.parse
from ws_includes.class_ws_error import WS_Error


def wp_remote_request(url: str, args: dict[str, Any] | None = None) -> dict[str, Any] | WS_Error:
    """Retrieve the raw response from the HTTP request using the retrieve methods."""
    params = dict(args or {})
    method = params.get("method", "GET").upper()
    headers = dict(params.get("headers", {}))
    body = params.get("body", None)
    timeout = float(params.get("timeout", 10.0))

    data_bytes: bytes | None = None
    if body:
        if isinstance(body, dict):
            data_bytes = urllib.parse.urlencode(body).encode("utf-8")
            headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        elif isinstance(body, str):
            data_bytes = body.encode("utf-8")
        elif isinstance(body, bytes):
            data_bytes = body

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp_body = resp.read().decode("utf-8", errors="ignore")
            resp_headers = dict(resp.headers.items())
            return {
                "response": {"code": resp.status, "message": resp.reason},
                "headers": resp_headers,
                "body": resp_body,
                "cookies": [],
            }
    except Exception as exc:
        return WS_Error("http_request_failed", str(exc))


def wp_remote_get(url: str, args: dict[str, Any] | None = None) -> dict[str, Any] | WS_Error:
    """Perform an HTTP GET request."""
    params = dict(args or {})
    params["method"] = "GET"
    return wp_remote_request(url, params)


def wp_remote_post(url: str, args: dict[str, Any] | None = None) -> dict[str, Any] | WS_Error:
    """Perform an HTTP POST request."""
    params = dict(args or {})
    params["method"] = "POST"
    return wp_remote_request(url, params)


def wp_remote_head(url: str, args: dict[str, Any] | None = None) -> dict[str, Any] | WS_Error:
    """Perform an HTTP HEAD request."""
    params = dict(args or {})
    params["method"] = "HEAD"
    return wp_remote_request(url, params)


def wp_remote_retrieve_body(response: Any) -> str:
    """Retrieve only the body from the raw response."""
    if isinstance(response, dict):
        return str(response.get("body", ""))
    return ""


def wp_remote_retrieve_response_code(response: Any) -> int:
    """Retrieve only the response code from the raw response."""
    if isinstance(response, dict) and "response" in response:
        return int(response["response"].get("code", 0))
    return 0


def wp_remote_retrieve_headers(response: Any) -> dict[str, str]:
    """Retrieve only the headers from the raw response."""
    if isinstance(response, dict):
        return dict(response.get("headers", {}))
    return {}
