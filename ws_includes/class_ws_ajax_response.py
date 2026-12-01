"""
Workshop AJAX XML Response (`ws_includes/class_ws_ajax_response.py`).
Python equivalent of `wp-includes/class-wp-ajax-response.php`.
"""

from typing import Any
from ws_includes.formatting import esc_html


class WS_Ajax_Response:
    """Formats structured XML AJAX responses for admin actions."""

    def __init__(self, args: dict[str, Any] | None = None) -> None:
        self.responses: list[dict[str, Any]] = []
        if args:
            self.add(args)

    def add(self, args: dict[str, Any]) -> None:
        self.responses.append(dict(args))

    def send(self) -> str:
        items = []
        for r in self.responses:
            what = esc_html(str(r.get("what", "object")))
            action = esc_html(str(r.get("action", what)))
            rid = int(r.get("id", 0))
            data = esc_html(str(r.get("data", "")))
            items.append(f"<response action='{action}_{rid}'><{what} id='{rid}'><response_data><![CDATA[{data}]]></response_data></{what}></response>")
        return f"<?xml version='1.0' encoding='UTF-8' standalone='yes'?><ws_ajax>{''.join(items)}</ws_ajax>"


WP_Ajax_Response = WS_Ajax_Response
