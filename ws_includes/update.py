"""
Workshop Core, Plugin, and Theme Update Checks (`ws_includes/update.py`).
Python equivalent of `wp-includes/update.php`.
"""

from typing import Any
from ws_includes.db import get_option, update_option
from ws_includes.version import ws_version


def ws_version_check() -> dict[str, Any]:
    info = {"version": ws_version, "status": "latest"}
    update_option("_site_transient_update_core", info)
    return info


def ws_update_plugins() -> dict[str, Any]:
    return get_option("_site_transient_update_plugins", {"checked": {}, "response": {}})


def ws_update_themes() -> dict[str, Any]:
    return get_option("_site_transient_update_themes", {"checked": {}, "response": {}})


wp_version_check = ws_version_check
wp_update_plugins = ws_update_plugins
wp_update_themes = ws_update_themes
