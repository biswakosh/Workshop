"""
Workshop Error Protection API (`ws_includes/error_protection.py`).
Python equivalent of `wp-includes/error-protection.php`.
"""

from ws_includes.class_ws_fatal_error_handler import WS_Fatal_Error_Handler
from ws_includes.class_ws_paused_extensions_storage import WS_Paused_Extensions_Storage
from ws_includes.class_ws_recovery_mode import WS_Recovery_Mode

_paused_plugins = WS_Paused_Extensions_Storage("plugin")
_paused_themes = WS_Paused_Extensions_Storage("theme")
_recovery_mode = WS_Recovery_Mode()
_fatal_handler = WS_Fatal_Error_Handler()


def ws_is_recovery_mode() -> bool:
    return _recovery_mode.is_active()


def ws_recovery_mode() -> WS_Recovery_Mode:
    return _recovery_mode


def ws_paused_plugins() -> WS_Paused_Extensions_Storage:
    return _paused_plugins


def ws_paused_themes() -> WS_Paused_Extensions_Storage:
    return _paused_themes


def ws_fatal_error_handler() -> WS_Fatal_Error_Handler:
    return _fatal_handler


wp_is_recovery_mode = ws_is_recovery_mode
wp_recovery_mode = ws_recovery_mode
wp_paused_plugins = ws_paused_plugins
wp_paused_themes = ws_paused_themes
wp_fatal_error_handler = ws_fatal_error_handler
