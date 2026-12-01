"""
Workshop Requests HTTP Transport (`ws_includes/requests/__init__.py`).
Python equivalent of `wp-includes/Requests/`.
"""

from ws_includes.http import (
    wp_remote_get,
    wp_remote_head,
    wp_remote_post,
    wp_remote_request,
    wp_remote_retrieve_body,
    wp_remote_retrieve_headers,
    wp_remote_retrieve_response_code,
)
from ws_includes.requests.session import WS_Requests_Session

Requests = WS_Requests_Session

__all__ = [
    "Requests",
    "WS_Requests_Session",
    "wp_remote_get",
    "wp_remote_post",
    "wp_remote_head",
    "wp_remote_request",
    "wp_remote_retrieve_body",
    "wp_remote_retrieve_headers",
    "wp_remote_retrieve_response_code",
]
