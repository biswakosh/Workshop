"""
Workshop View Config Data (`ws_includes/class_ws_view_config_data.py`).
Python equivalent of `wp-includes/class-wp-view-config-data.php`.
"""

from typing import Any


class WS_View_Config_Data:
    """Stores DataViews/UI view layout configuration data."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        self.data = dict(data or {"type": "table", "perPage": 20, "fields": []})

    def get_data(self) -> dict[str, Any]:
        return dict(self.data)


WP_View_Config_Data = WS_View_Config_Data
