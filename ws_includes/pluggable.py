"""
Workshop Pluggable Functions (`ws_includes/pluggable.py`).
Python equivalent of WordPress `wp-includes/pluggable.php`.
"""

from typing import Any, Optional
from ws_includes.auth import hash_password, verify_password
from ws_includes.class_ws_user import WS_User
from ws_includes.user import wp_get_current_user, set_current_user


def wp_set_current_user_pluggable(id: int, name: str = "") -> WS_User:
    """Set current user by ID."""
    u = WS_User.get_instance(id)
    if u:
        set_current_user(u)
        return u
    return wp_get_current_user()


def wp_validate_auth_cookie(cookie: str = "", scheme: str = "logged_in") -> int:
    """Validate authentication cookie."""
    if not cookie:
        return 0
    from ws_includes.auth import get_user_by_session
    u = get_user_by_session(cookie)
    return u["ID"] if u else 0


def wp_mail(to: str | list[str], subject: str, message: str, headers: str | list[str] = "", attachments: str | list[str] = "") -> bool:
    """Send email via Workshop mail subsystem."""
    from ws_includes.mail import send_ws_mail
    recipients = [to] if isinstance(to, str) else to
    for r in recipients:
        send_ws_mail(r, subject, message)
    return True
