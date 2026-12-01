"""
Workshop Fatal Error Handler (`ws_includes/class_ws_fatal_error_handler.py`).
Python equivalent of `wp-includes/class-wp-fatal-error-handler.php`.
"""

from typing import Any
from ws_includes.formatting import esc_html


class WS_Fatal_Error_Handler:
    """Renders safe fallback output when an unhandled exception occurs."""

    def handle(self, error: dict[str, Any] | Exception | None = None) -> str:
        msg = esc_html(str(error or "There has been a critical error on this website."))
        return f"<!doctype html><html><body><h1>Workshop Technical Issue</h1><p>{msg}</p></body></html>"


WP_Fatal_Error_Handler = WS_Fatal_Error_Handler
