"""
Workshop Recovery Mode Coordinator (`ws_includes/class_ws_recovery_mode.py`).
Python equivalent of `wp-includes/class-wp-recovery-mode.php`.
"""

from typing import Any
from ws_includes.class_ws_recovery_mode_cookie_service import WS_Recovery_Mode_Cookie_Service
from ws_includes.class_ws_recovery_mode_email_service import WS_Recovery_Mode_Email_Service
from ws_includes.class_ws_recovery_mode_link_service import WS_Recovery_Mode_Link_Service


class WS_Recovery_Mode:
    """Coordinates fatal error recovery mode."""

    def __init__(self) -> None:
        self.is_active_flag: bool = False
        self.cookie_service = WS_Recovery_Mode_Cookie_Service()
        self.email_service = WS_Recovery_Mode_Email_Service()
        self.link_service = WS_Recovery_Mode_Link_Service(cookie_service=self.cookie_service)

    def is_active(self) -> bool:
        return self.is_active_flag

    def handle_error(self, error: dict[str, Any]) -> bool:
        self.email_service.maybe_send_recovery_mode_email(86400, error)
        return True


WP_Recovery_Mode = WS_Recovery_Mode
