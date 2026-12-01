"""
Workshop Locale Switcher (`ws_includes/class_ws_locale_switcher.py`).
Python equivalent of `wp-includes/class-wp-locale-switcher.php`.
"""


class WS_Locale_Switcher:
    """Manages temporary locale switching stack."""

    def __init__(self) -> None:
        self.stack: list[str] = ["en_US"]

    def switch_to_locale(self, locale: str) -> bool:
        self.stack.append(locale)
        return True

    def restore_previous_locale(self) -> str:
        if len(self.stack) > 1:
            self.stack.pop()
        return self.stack[-1]

    def get_current_locale(self) -> str:
        return self.stack[-1]


WP_Locale_Switcher = WS_Locale_Switcher
