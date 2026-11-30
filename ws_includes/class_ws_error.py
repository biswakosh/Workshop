"""
Workshop Error Handling Class (`ws_includes/class_ws_error.py`).
Python equivalent of WordPress `wp-includes/class-wp-error.php`.
"""

from typing import Any


class WS_Error:
    """Workshop Error container class, mirroring WP_Error."""

    def __init__(self, code: str = "", message: str = "", data: Any = "") -> None:
        self.errors: dict[str, list[str]] = {}
        self.error_data: dict[str, Any] = {}
        if code:
            self.add(code, message, data)

    def add(self, code: str, message: str, data: Any = "") -> None:
        if code not in self.errors:
            self.errors[code] = []
        self.errors[code].append(message)
        if data:
            self.error_data[code] = data

    def get_error_codes(self) -> list[str]:
        return list(self.errors.keys())

    def get_error_code(self) -> str:
        codes = self.get_error_codes()
        return codes[0] if codes else ""

    def get_error_messages(self, code: str = "") -> list[str]:
        if not code:
            all_msgs: list[str] = []
            for msgs in self.errors.values():
                all_msgs.extend(msgs)
            return all_msgs
        return self.errors.get(code, [])

    def get_error_message(self, code: str = "") -> str:
        msgs = self.get_error_messages(code)
        return msgs[0] if msgs else ""

    def get_error_data(self, code: str = "") -> Any:
        target = code or self.get_error_code()
        return self.error_data.get(target, None)

    def has_errors(self) -> bool:
        return bool(self.errors)

    def __bool__(self) -> bool:
        return not self.has_errors()

    def __repr__(self) -> str:
        return f"<WS_Error {self.get_error_code()}: {self.get_error_message()}>"


# WordPress compatibility alias
WP_Error = WS_Error


def is_ws_error(thing: Any) -> bool:
    """Check whether the passed parameter is a WS_Error object."""
    return isinstance(thing, WS_Error)


# WordPress compatibility alias
is_wp_error = is_ws_error
