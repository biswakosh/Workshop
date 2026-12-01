"""
Workshop User Meta Session Tokens (`ws_includes/class_ws_user_meta_session_tokens.py`).
Python equivalent of `wp-includes/class-wp-user-meta-session-tokens.php`.
"""

from typing import Any
from ws_includes.class_ws_session_tokens import WS_Session_Tokens
from ws_includes.db import get_user_meta, update_user_meta


class WS_User_Meta_Session_Tokens(WS_Session_Tokens):
    """Stores session token records in user meta and sessions table."""

    def get_all(self) -> list[dict[str, Any]]:
        tokens = get_user_meta(self.user_id, "session_tokens", True)
        return tokens if isinstance(tokens, list) else []

    def destroy_others(self, token_to_keep: str) -> None:
        update_user_meta(self.user_id, "session_tokens", [t for t in self.get_all() if t.get("token") == token_to_keep])


WP_User_Meta_Session_Tokens = WS_User_Meta_Session_Tokens
