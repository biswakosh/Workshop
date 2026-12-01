"""
Workshop Core Settings Abilities (`ws_includes/abilities/class_ws_abilities_settings.py`).
Python equivalent of `wp-includes/abilities/class-wp-abilities-settings.php`.
"""

from typing import Any
from ws_includes.abilities_api import ws_register_ability
from ws_includes.db import get_option, update_option


class WS_Abilities_Settings:
    """Registers site info and settings abilities."""

    @staticmethod
    def register() -> None:
        ws_register_ability(
            "core/get-site-info",
            {
                "label": "Get Site Info",
                "description": "Retrieve core site metadata such as name, description, and URL.",
                "category": "settings",
                "execute_callback": WS_Abilities_Settings.get_site_info,
            },
        )
        ws_register_ability(
            "core/update-site-info",
            {
                "label": "Update Site Info",
                "description": "Update basic site title or tagline.",
                "category": "settings",
                "execute_callback": WS_Abilities_Settings.update_site_info,
            },
        )

    @staticmethod
    def get_site_info(args: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "name": get_option("blogname", "Workshop Site"),
            "description": get_option("blogdescription", "Just another Workshop site"),
            "url": get_option("siteurl", "http://localhost:3000"),
            "home": get_option("home", "http://localhost:3000"),
            "admin_email": get_option("admin_email", "admin@example.com"),
            "language": get_option("WSLANG", "en_US"),
            "timezone_string": get_option("timezone_string", "UTC"),
        }

    @staticmethod
    def update_site_info(args: dict[str, Any] | None = None) -> dict[str, Any]:
        data = args or {}
        for key in ("blogname", "blogdescription", "timezone_string", "posts_per_page"):
            if key in data:
                update_option(key, data[key])
        return WS_Abilities_Settings.get_site_info()


WP_Abilities_Settings = WS_Abilities_Settings
