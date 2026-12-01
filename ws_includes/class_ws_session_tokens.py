"""
Workshop Session Tokens Base (`ws_includes/class_ws_session_tokens.py`).
Python equivalent of `wp-includes/class-wp-session-tokens.php`.
"""

from typing import Any
from ws_includes.auth import create_session, destroy_session


class WS_Session_Tokens:
    """Abstract-style session token manager for authenticated users."""

    def __init__(self, user_id: int) -> None:
        self.user_id = int(user_id)

    @classmethod
    def get_instance(cls, user_id: int) -> "WS_Session_Tokens":
        return cls(user_id)

    def create(self, expiration: int = 86400) -> str:
        return create_session(self.user_id)

    def destroy(self, token: str) -> None:
        destroy_session(token)

    def get_all(self) -> list[dict[str, Any]]:
        return []


WP_Session_Tokens = WS_Session_Tokens
