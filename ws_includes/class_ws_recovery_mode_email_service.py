"""
Workshop Recovery Mode Email Service (`ws_includes/class_ws_recovery_mode_email_service.py`).
Python equivalent of `wp-includes/class-wp-recovery-mode-email-service.php`.
"""

from typing import Any
from ws_includes.db import get_option
from ws_includes.mail import send_ws_mail


class WS_Recovery_Mode_Email_Service:
    """Sends recovery mode notification emails to site administrators."""

    def maybe_send_recovery_mode_email(self, rate_limit: int, error: dict[str, Any], extension: dict[str, Any] | None = None) -> bool:
        admin_email = str(get_option("admin_email", "admin@example.com"))
        site_name = str(get_option("blogname", "Workshop Site"))
        subject = f"[{site_name}] Your Site is Experiencing a Technical Issue"
        message = f"Workshop caught an error: {error.get('message', 'Unknown error')}."
        return bool(send_ws_mail(admin_email, subject, message))


WP_Recovery_Mode_Email_Service = WS_Recovery_Mode_Email_Service
