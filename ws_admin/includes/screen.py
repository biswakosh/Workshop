"""
Workshop Screen Helpers (`ws_admin/includes/screen.py`).
Python equivalent of `wp-admin/includes/screen.php`.
"""

from ws_admin.includes.class_ws_screen import WS_Screen, get_current_screen, set_current_screen


def convert_to_screen(hook_name: str) -> WS_Screen:
    return WS_Screen.get(hook_name)


def add_screen_option(option: str, args: dict | None = None) -> None:
    scr = get_current_screen()
    if scr:
        scr.add_option(option, args or {})


__all__ = ["WS_Screen", "get_current_screen", "set_current_screen", "convert_to_screen", "add_screen_option"]
