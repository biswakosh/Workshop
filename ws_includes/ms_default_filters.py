"""
Workshop Multisite Default Filters (`ws_includes/ms_default_filters.py`).
Python equivalent of `wp-includes/ms-default-filters.php`.
"""

from ws_includes.hooks import add_action


def ms_register_default_filters() -> None:
    add_action("init", lambda: None)
