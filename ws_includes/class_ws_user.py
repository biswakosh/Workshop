"""
Workshop User Object Class (`ws_includes/class_ws_user.py`).
Python equivalent of WordPress `wp-includes/class-wp-user.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.db import get_user_meta, update_user_meta, wsdb


class WS_User:
    """Core class used to implement the User object."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        raw = data or {}
        self.ID: int = int(raw.get("ID", 0))
        self.user_login: str = str(raw.get("user_login", ""))
        self.user_nicename: str = str(raw.get("user_nicename", ""))
        self.user_email: str = str(raw.get("user_email", ""))
        self.user_url: str = str(raw.get("user_url", ""))
        self.user_registered: str = str(raw.get("user_registered", ""))
        self.user_status: int = int(raw.get("user_status", 0))
        self.display_name: str = str(raw.get("display_name", self.user_login))
        self.user_role: str = str(raw.get("user_role", "subscriber"))
        self.roles: list[str] = [self.user_role]
        self.caps: dict[str, bool] = self._init_caps()

    def _init_caps(self) -> dict[str, bool]:
        role_map = {
            "administrator": {
                "manage_options": True,
                "edit_theme_options": True,
                "activate_plugins": True,
                "edit_plugins": True,
                "edit_themes": True,
                "edit_users": True,
                "delete_users": True,
                "create_users": True,
                "publish_posts": True,
                "edit_posts": True,
                "delete_posts": True,
                "edit_published_posts": True,
                "delete_published_posts": True,
                "edit_others_posts": True,
                "delete_others_posts": True,
                "read": True,
                "upload_files": True,
            },
            "editor": {
                "publish_posts": True,
                "edit_posts": True,
                "delete_posts": True,
                "edit_published_posts": True,
                "delete_published_posts": True,
                "edit_others_posts": True,
                "delete_others_posts": True,
                "read": True,
                "upload_files": True,
            },
            "author": {
                "publish_posts": True,
                "edit_posts": True,
                "delete_posts": True,
                "edit_published_posts": True,
                "delete_published_posts": True,
                "read": True,
                "upload_files": True,
            },
            "contributor": {
                "edit_posts": True,
                "delete_posts": True,
                "read": True,
            },
            "subscriber": {
                "read": True,
            },
        }
        return dict(role_map.get(self.user_role, {"read": True}))

    def has_cap(self, cap: str, *args: Any) -> bool:
        if self.user_role == "administrator":
            return True
        return bool(self.caps.get(cap, False))

    def get_meta(self, key: str, default: Any = "") -> Any:
        return get_user_meta(self.ID, key, default)

    def set_meta(self, key: str, value: Any) -> None:
        update_user_meta(self.ID, key, value)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ID": self.ID,
            "user_login": self.user_login,
            "user_nicename": self.user_nicename,
            "user_email": self.user_email,
            "user_url": self.user_url,
            "user_registered": self.user_registered,
            "display_name": self.display_name,
            "user_role": self.user_role,
            "roles": self.roles,
        }

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item, None)

    def __setitem__(self, key: str, value: Any) -> None:
        setattr(self, key, value)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    @classmethod
    def get_instance(cls, user_id: int) -> Optional["WS_User"]:
        p = ws_config.WS_TABLE_PREFIX
        row = wsdb.get_row(f"SELECT * FROM {p}users WHERE ID = ?", (user_id,))
        return cls(row) if row else None


# WordPress compatibility alias
WP_User = WS_User
