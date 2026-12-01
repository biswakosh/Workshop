"""
Workshop Legacy HTTP Loader (`ws_includes/class_http.py`).
Python equivalent of `wp-includes/class-http.php`.
"""

from ws_includes.class_ws_http import WP_Http, WS_Http
from ws_includes.http import wp_remote_get, wp_remote_post, wp_remote_request

__all__ = ["WS_Http", "WP_Http", "wp_remote_request", "wp_remote_get", "wp_remote_post"]
