"""
Workshop View Config API (`ws_includes/view_config.py`).
Python equivalent of `wp-includes/view-config.php`.
"""

from ws_includes.class_ws_view_config_data import WS_View_Config_Data


def get_default_view_config(view_name: str = "posts") -> WS_View_Config_Data:
    return WS_View_Config_Data({"type": "table", "perPage": 20, "view": view_name})
