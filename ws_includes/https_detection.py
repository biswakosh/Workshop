"""
Workshop HTTPS Detection (`ws_includes/https_detection.py`).
Python equivalent of `wp-includes/https-detection.php`.
"""

from ws_includes.db import get_option, update_option


def ws_is_using_https() -> bool:
    siteurl = str(get_option("siteurl", ""))
    home = str(get_option("home", ""))
    return siteurl.startswith("https://") and home.startswith("https://")


def ws_is_https_supported() -> bool:
    return bool(get_option("https_supported", True))


def ws_update_https_detection_errors() -> None:
    update_option("https_detection_errors", [])


wp_is_using_https = ws_is_using_https
wp_is_https_supported = ws_is_https_supported
wp_update_https_detection_errors = ws_update_https_detection_errors
