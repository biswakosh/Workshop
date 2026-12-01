"""
Workshop Customize Setting (`ws_includes/class_ws_customize_setting.py`).
Python equivalent of `wp-includes/class-wp-customize-setting.php`.
"""

from typing import Any
from ws_includes.db import get_option, update_option


class WS_Customize_Setting:
    """Represents a Theme Customizer setting value persisted in options or theme_mods."""

    def __init__(self, manager: Any, id: str, args: dict[str, Any] | None = None) -> None:
        self.manager = manager
        self.id = id
        opts = args or {}
        self.default = opts.get("default", "")
        self.type = str(opts.get("type", "theme_mod"))

    def value(self) -> Any:
        return get_option(self.id, self.default)

    def save(self, value: Any) -> None:
        update_option(self.id, value)


WP_Customize_Setting = WS_Customize_Setting
