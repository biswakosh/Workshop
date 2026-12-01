"""
Workshop UTF-8 Loader (`ws_includes/utf8.py`).
Python equivalent of `wp-includes/utf8.php`.
"""

from ws_includes.compat_utf8 import wp_is_valid_utf8, wp_scrub_utf8, ws_is_valid_utf8, ws_scrub_utf8

__all__ = ["ws_is_valid_utf8", "ws_scrub_utf8", "wp_is_valid_utf8", "wp_scrub_utf8"]
