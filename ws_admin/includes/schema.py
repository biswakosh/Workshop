"""
Workshop Database Schema & Upgrade Helpers (`ws_admin/includes/schema.py` & `upgrade.py`).
Python equivalent of `wp-admin/includes/schema.php`.
"""

import ws_config
from ws_includes.db import init_schema, update_option


def ws_get_db_schema() -> dict[str, str]:
    p = ws_config.WS_TABLE_PREFIX
    return {
        "posts": f"{p}posts",
        "postmeta": f"{p}postmeta",
        "terms": f"{p}terms",
        "term_taxonomy": f"{p}term_taxonomy",
        "term_relationships": f"{p}term_relationships",
        "users": f"{p}users",
        "usermeta": f"{p}usermeta",
        "comments": f"{p}comments",
        "options": f"{p}options",
        "links": f"{p}links",
        "app_passwords": f"{p}app_passwords",
    }


def ws_install_defaults() -> None:
    init_schema()
    update_option("ws_db_version", ws_config.WS_VERSION)
