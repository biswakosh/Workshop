"""
Workshop Upgrade Routines (`ws_admin/includes/upgrade.py`).
Python equivalent of `wp-admin/includes/upgrade.php`.
"""

from ws_admin.includes.schema import ws_install_defaults
from ws_includes.db import init_schema


def ws_upgrade() -> bool:
    ws_install_defaults()
    return True


def db_delta() -> bool:
    init_schema()
    return True
