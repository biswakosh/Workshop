"""
Workshop Core Users Abilities (`ws_includes/abilities/class_ws_abilities_users.py`).
Python equivalent of `wp-includes/abilities/class-wp-abilities-users.php`.
"""

from typing import Any
from ws_includes.abilities_api import ws_register_ability
from ws_includes.user import get_user_by, get_users


class WS_Abilities_Users:
    """Registers core user lookup abilities."""

    @staticmethod
    def register() -> None:
        ws_register_ability(
            "core/get-user-info",
            {
                "label": "Get User Info",
                "description": "Retrieve public profile details for a Workshop user.",
                "category": "users",
                "execute_callback": WS_Abilities_Users.get_user_info,
            },
        )
        ws_register_ability(
            "core/list-users",
            {
                "label": "List Users",
                "description": "List registered Workshop users.",
                "category": "users",
                "execute_callback": WS_Abilities_Users.list_users,
            },
        )

    @staticmethod
    def get_user_info(args: dict[str, Any] | None = None) -> dict[str, Any] | None:
        data = args or {}
        if "id" in data:
            u = get_user_by("id", data["id"])
        elif "login" in data:
            u = get_user_by("login", data["login"])
        elif "email" in data:
            u = get_user_by("email", data["email"])
        else:
            return None
        if not u:
            return None
        return u.to_dict() if hasattr(u, "to_dict") else {k: v for k, v in dict(u).items() if k != "user_pass"}

    @staticmethod
    def list_users(args: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        users = get_users(args or {})
        return [u.to_dict() if hasattr(u, "to_dict") else {k: v for k, v in dict(u).items() if k != "user_pass"} for u in users]


WP_Abilities_Users = WS_Abilities_Users
