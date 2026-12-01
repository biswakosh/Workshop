"""
Workshop Recovery Mode Cookie Service (`ws_includes/class_ws_recovery_mode_cookie_service.py`).
Python equivalent of `wp-includes/class-wp-recovery-mode-cookie-service.php`.
"""

import secrets


class WS_Recovery_Mode_Cookie_Service:
    """Manages recovery mode session cookies."""

    COOKIE_NAME = "ws_recovery_mode"

    def set_cookie(self) -> str:
        return secrets.token_urlsafe(24)

    def clear_cookie(self) -> None:
        pass

    def validate_cookie(self, cookie: str = "") -> bool:
        return bool(cookie)


WP_Recovery_Mode_Cookie_Service = WS_Recovery_Mode_Cookie_Service
