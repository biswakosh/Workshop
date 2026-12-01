"""
Workshop Multisite Settings Initialization (`ws_includes/ms_settings.py`).
Python equivalent of `wp-includes/ms-settings.php`.
"""

from ws_includes.ms_default_constants import ms_initial_constants
from ws_includes.ms_load import ms_load_current_site_and_network


def init_multisite() -> dict[str, object]:
    return {
        "constants": ms_initial_constants(),
        **ms_load_current_site_and_network(),
    }
