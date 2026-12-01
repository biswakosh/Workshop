"""
Workshop Recovery Mode Key Service (`ws_includes/class_ws_recovery_mode_key_service.py`).
Python equivalent of `wp-includes/class-wp-recovery-mode-key-service.php`.
"""

import secrets
from ws_includes.db import get_option, update_option


class WS_Recovery_Mode_Key_Service:
    """Generates and validates single-use recovery mode keys."""

    OPTION_NAME = "ws_recovery_keys"

    def generate_recovery_mode_token(self) -> str:
        return secrets.token_hex(12)

    def generate_and_store_recovery_mode_key(self, token: str) -> str:
        key = secrets.token_urlsafe(24)
        keys = get_option(self.OPTION_NAME, {})
        if not isinstance(keys, dict):
            keys = {}
        keys[token] = key
        update_option(self.OPTION_NAME, keys)
        return key

    def validate_recovery_mode_key(self, token: str, key: str, ttl: int = 86400) -> bool:
        keys = get_option(self.OPTION_NAME, {})
        return isinstance(keys, dict) and keys.get(token) == key


WP_Recovery_Mode_Key_Service = WS_Recovery_Mode_Key_Service
