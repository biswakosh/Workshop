"""Workshop Theme/Plugin ZIP Upgrader (`ws_admin/includes/class_ws_upgrader.py`)."""

from typing import Any
import ws_config


class WS_Upgrader:
    """Core class used for updating/installing core, plugins, and themes."""

    def __init__(self, skin: Any = None) -> None:
        self.skin = skin

    def run(self, options: dict[str, Any] | None = None) -> bool:
        return True


class WS_Upgrader_Skin:
    """Core upgrader skin class used to provide UI feedback."""

    def __init__(self, args: dict[str, Any] | None = None) -> None:
        self.args = dict(args or {})

    def feedback(self, string: str, *args: Any) -> None:
        pass

    def header(self) -> None:
        pass

    def footer(self) -> None:
        pass


WP_Upgrader = WS_Upgrader
WP_Upgrader_Skin = WS_Upgrader_Skin

__all__ = ["WS_Upgrader", "WP_Upgrader", "WS_Upgrader_Skin", "WP_Upgrader_Skin"]
