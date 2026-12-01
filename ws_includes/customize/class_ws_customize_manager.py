"""
Workshop Customize Manager (`ws_includes/customize/class_ws_customize_manager.py`).
Python equivalent of `wp-includes/customize/class-wp-customize-manager.php`.
"""

from typing import Any
from ws_includes.db import get_option, update_option


class WS_Customize_Manager:
    """Manages Theme Customizer panels, sections, settings, and controls."""

    def __init__(self) -> None:
        self.panels: dict[str, dict[str, Any]] = {}
        self.sections: dict[str, dict[str, Any]] = {}
        self.settings: dict[str, dict[str, Any]] = {}
        self.controls: dict[str, dict[str, Any]] = {}

    def add_panel(self, panel_id: str, args: dict[str, Any] | None = None) -> None:
        self.panels[panel_id] = dict(args or {})

    def add_section(self, section_id: str, args: dict[str, Any] | None = None) -> None:
        self.sections[section_id] = dict(args or {})

    def add_setting(self, setting_id: str, args: dict[str, Any] | None = None) -> None:
        self.settings[setting_id] = dict(args or {})

    def add_control(self, control_id: str, args: dict[str, Any] | None = None) -> None:
        self.controls[control_id] = dict(args or {})

    def get_setting_value(self, setting_id: str, default: Any = "") -> Any:
        return get_option(setting_id, default)

    def save_setting(self, setting_id: str, value: Any) -> None:
        update_option(setting_id, value)


WP_Customize_Manager = WS_Customize_Manager
