"""
Workshop Screen API (`ws_admin/includes/class_ws_screen.py`).
Python equivalent of `wp-admin/includes/class-wp-screen.php`.
"""

from dataclasses import dataclass, field
from typing import Any, Optional

_CURRENT_SCREEN: Optional["WS_Screen"] = None


@dataclass
class WS_Screen:
    id: str = "dashboard"
    base: str = "dashboard"
    post_type: str = ""
    taxonomy: str = ""
    action: str = ""
    parent_base: str = "dashboard"
    parent_file: str = "index.py"
    help_tabs: list[dict[str, str]] = field(default_factory=list)
    help_sidebar: str = ""
    options: dict[str, Any] = field(default_factory=dict)

    def add_help_tab(self, tab_id: str, title: str, content: str) -> None:
        self.help_tabs.append({"id": tab_id, "title": title, "content": content})

    def set_help_sidebar(self, content: str) -> None:
        self.help_sidebar = content

    def add_option(self, option: str, args: Any = None) -> None:
        self.options[option] = args

    def get_option(self, option: str, default: Any = None) -> Any:
        return self.options.get(option, default)

    @classmethod
    def get(cls, hook_name: str = "") -> "WS_Screen":
        clean = (hook_name or "dashboard").strip("/").replace(".py", "")
        return cls(id=clean or "dashboard", base=clean or "dashboard")


def get_current_screen() -> Optional[WS_Screen]:
    return _CURRENT_SCREEN


def set_current_screen(hook_name: str = "") -> WS_Screen:
    global _CURRENT_SCREEN
    _CURRENT_SCREEN = WS_Screen.get(hook_name)
    return _CURRENT_SCREEN
