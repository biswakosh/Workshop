"""
Workshop Theme JSON Data Container (`ws_includes/class_ws_theme_json_data.py`).
Python equivalent of `wp-includes/class-wp-theme-json-data.php`.
"""

from typing import Any


class WS_Theme_JSON_Data:
    """Immutable-style container for theme.json layer data."""

    def __init__(self, data: dict[str, Any] | None = None, origin: str = "theme") -> None:
        self._data = dict(data or {"version": 3})
        self._origin = origin

    def get_data(self) -> dict[str, Any]:
        return dict(self._data)

    def update_with(self, new_data: dict[str, Any]) -> "WS_Theme_JSON_Data":
        merged = dict(self._data)
        merged.update(new_data)
        return WS_Theme_JSON_Data(merged, self._origin)


WP_Theme_JSON_Data = WS_Theme_JSON_Data
