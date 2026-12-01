"""
Workshop Multisite Default Constants (`ws_includes/ms_default_constants.py`).
Python equivalent of `wp-includes/ms-default-constants.php`.
"""

import ws_config


def ms_initial_constants() -> dict[str, object]:
    return {
        "MULTISITE": bool(getattr(ws_config, "WS_MULTISITE", False)),
        "SUBDOMAIN_INSTALL": False,
        "SITE_ID_CURRENT_SITE": 1,
        "BLOG_ID_CURRENT_SITE": 1,
    }
