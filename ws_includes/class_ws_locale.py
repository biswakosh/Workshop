"""
Workshop Locale Class (`ws_includes/class_ws_locale.py`).
Python equivalent of `wp-includes/class-wp-locale.php`.
"""

import calendar


class WS_Locale:
    """Stores localized weekday, month, and text direction metadata."""

    def __init__(self) -> None:
        self.weekday = list(calendar.day_name)
        self.weekday_abbrev = list(calendar.day_abbr)
        self.month = [calendar.month_name[i] for i in range(1, 13)]
        self.month_abbrev = [calendar.month_abbr[i] for i in range(1, 13)]
        self.text_direction = "ltr"

    def is_rtl(self) -> bool:
        return self.text_direction == "rtl"


WP_Locale = WS_Locale
