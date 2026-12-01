"""
Workshop Application Passwords (`ws_includes/class_ws_application_passwords.py`).
Python equivalent of `wp-includes/class-wp-application-passwords.php`.
"""

from typing import Any
from ws_includes.auth import (
    create_application_password,
    list_application_passwords,
    revoke_application_password,
)


class WS_Application_Passwords:
    """Manages per-user REST API application passwords."""

    @staticmethod
    def create_new_application_password(user_id: int, args: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
        name = str((args or {}).get("name", "Workshop App"))
        created = create_application_password(user_id, name)
        return created["password"], created

    @staticmethod
    def get_user_application_passwords(user_id: int) -> list[dict[str, Any]]:
        return list_application_passwords(user_id)

    @staticmethod
    def delete_application_password(user_id: int, uuid: str) -> bool:
        return revoke_application_password(user_id, uuid)


WP_Application_Passwords = WS_Application_Passwords
