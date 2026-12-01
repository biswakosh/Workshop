"""
Workshop Locale Global Loader (`ws_includes/locale.py`).
Python equivalent of `wp-includes/locale.php`.
"""

from ws_includes.class_ws_locale import WP_Locale, WS_Locale
from ws_includes.class_ws_locale_switcher import WP_Locale_Switcher, WS_Locale_Switcher

ws_locale = WS_Locale()
ws_locale_switcher = WS_Locale_Switcher()

__all__ = ["WS_Locale", "WP_Locale", "WS_Locale_Switcher", "WP_Locale_Switcher", "ws_locale", "ws_locale_switcher"]
