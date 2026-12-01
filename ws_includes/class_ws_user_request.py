"""
Workshop Privacy User Request (`ws_includes/class_ws_user_request.py`).
Python equivalent of `wp-includes/class-wp-user-request.php`.
"""

from typing import Any


class WS_User_Request:
    """Represents a personal data export or erasure request."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        raw = data or {}
        self.ID = int(raw.get("ID", 0))
        self.user_id = int(raw.get("post_author", 0))
        self.email = str(raw.get("post_title", ""))
        self.action_name = str(raw.get("post_name", ""))
        self.status = str(raw.get("post_status", "request-pending"))


WP_User_Request = WS_User_Request
