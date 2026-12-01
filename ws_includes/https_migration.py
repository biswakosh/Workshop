"""
Workshop HTTPS Migration (`ws_includes/https_migration.py`).
Python equivalent of `wp-includes/https-migration.php`.
"""

from ws_includes.db import get_option, update_option


def ws_update_urls_to_https() -> bool:
    for key in ("siteurl", "home"):
        val = str(get_option(key, ""))
        if val.startswith("http://"):
            update_option(key, "https://" + val[len("http://"):])
    return True


wp_update_urls_to_https = ws_update_urls_to_https
