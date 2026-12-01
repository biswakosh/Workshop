"""
Workshop Core Abilities Package (`ws_includes/abilities/__init__.py`).
Python equivalent of `wp-includes/abilities.php` and `wp-includes/abilities/`.
"""

from ws_includes.abilities.class_ws_abilities_content import WP_Abilities_Content, WS_Abilities_Content
from ws_includes.abilities.class_ws_abilities_settings import WP_Abilities_Settings, WS_Abilities_Settings
from ws_includes.abilities.class_ws_abilities_users import WP_Abilities_Users, WS_Abilities_Users


def ws_register_core_abilities() -> None:
    """Register all built-in Workshop core abilities."""
    WS_Abilities_Content.register()
    WS_Abilities_Settings.register()
    WS_Abilities_Users.register()


wp_register_core_abilities = ws_register_core_abilities

__all__ = [
    "WS_Abilities_Content",
    "WP_Abilities_Content",
    "WS_Abilities_Settings",
    "WP_Abilities_Settings",
    "WS_Abilities_Users",
    "WP_Abilities_Users",
    "ws_register_core_abilities",
    "wp_register_core_abilities",
]
