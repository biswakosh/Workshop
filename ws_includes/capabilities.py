"""
Workshop Roles and Capabilities (`ws_includes/capabilities.py`).
Python equivalent of WordPress `wp-includes/capabilities.php`.
"""

from typing import Any, Optional


class WS_Role:
    """Workshop Role class."""

    def __init__(self, name: str, capabilities: dict[str, bool]) -> None:
        self.name = name
        self.capabilities = dict(capabilities)

    def add_cap(self, cap: str, grant: bool = True) -> None:
        self.capabilities[cap] = grant

    def remove_cap(self, cap: str) -> None:
        if cap in self.capabilities:
            del self.capabilities[cap]

    def has_cap(self, cap: str) -> bool:
        return bool(self.capabilities.get(cap, False))


WP_Role = WS_Role


class WS_Roles:
    """Workshop Roles container."""

    def __init__(self) -> None:
        self.roles: dict[str, dict[str, Any]] = {
            "administrator": {
                "name": "Administrator",
                "capabilities": {
                    "switch_themes": True,
                    "edit_themes": True,
                    "activate_plugins": True,
                    "edit_plugins": True,
                    "edit_users": True,
                    "edit_files": True,
                    "manage_options": True,
                    "moderate_comments": True,
                    "manage_categories": True,
                    "manage_links": True,
                    "upload_files": True,
                    "import": True,
                    "unfiltered_html": True,
                    "edit_posts": True,
                    "edit_others_posts": True,
                    "edit_published_posts": True,
                    "publish_posts": True,
                    "edit_pages": True,
                    "read": True,
                    "publish_pages": True,
                    "edit_others_pages": True,
                    "edit_published_pages": True,
                    "delete_pages": True,
                    "delete_others_pages": True,
                    "delete_published_pages": True,
                    "delete_posts": True,
                    "delete_others_posts": True,
                    "delete_published_posts": True,
                    "delete_private_posts": True,
                    "edit_private_posts": True,
                    "read_private_posts": True,
                    "delete_private_pages": True,
                    "edit_private_pages": True,
                    "read_private_pages": True,
                    "delete_users": True,
                    "create_users": True,
                    "unfiltered_upload": True,
                    "edit_dashboard": True,
                    "customize": True,
                    "delete_site": True,
                },
            },
            "editor": {
                "name": "Editor",
                "capabilities": {
                    "moderate_comments": True,
                    "manage_categories": True,
                    "manage_links": True,
                    "upload_files": True,
                    "unfiltered_html": True,
                    "edit_posts": True,
                    "edit_others_posts": True,
                    "edit_published_posts": True,
                    "publish_posts": True,
                    "edit_pages": True,
                    "read": True,
                    "publish_pages": True,
                    "edit_others_pages": True,
                    "edit_published_pages": True,
                    "delete_pages": True,
                    "delete_others_pages": True,
                    "delete_published_pages": True,
                    "delete_posts": True,
                    "delete_others_posts": True,
                    "delete_published_posts": True,
                },
            },
            "author": {
                "name": "Author",
                "capabilities": {
                    "upload_files": True,
                    "edit_posts": True,
                    "edit_published_posts": True,
                    "publish_posts": True,
                    "read": True,
                    "delete_posts": True,
                    "delete_published_posts": True,
                },
            },
            "contributor": {
                "name": "Contributor",
                "capabilities": {
                    "edit_posts": True,
                    "read": True,
                    "delete_posts": True,
                },
            },
            "subscriber": {
                "name": "Subscriber",
                "capabilities": {
                    "read": True,
                },
            },
        }

    def get_role(self, role: str) -> Optional[WS_Role]:
        if role in self.roles:
            return WS_Role(role, self.roles[role]["capabilities"])
        return None

    def add_role(self, role: str, display_name: str, capabilities: dict[str, bool] | None = None) -> Optional[WS_Role]:
        self.roles[role] = {"name": display_name, "capabilities": capabilities or {}}
        return self.get_role(role)

    def remove_role(self, role: str) -> None:
        if role in self.roles:
            del self.roles[role]


WP_Roles = WS_Roles
_global_roles = WS_Roles()


def get_role(role: str) -> Optional[WS_Role]:
    """Retrieve a role object."""
    return _global_roles.get_role(role)


def add_role(role: str, display_name: str, capabilities: dict[str, bool] | None = None) -> Optional[WS_Role]:
    """Add a role, if it does not already exist."""
    return _global_roles.add_role(role, display_name, capabilities)


def remove_role(role: str) -> None:
    """Remove a role, if it exists."""
    _global_roles.remove_role(role)


def map_meta_cap(cap: str, user_id: int, *args: Any) -> list[str]:
    """Map a capability to the primitive capabilities required of the given user to satisfy the capability being checked."""
    return [cap]
