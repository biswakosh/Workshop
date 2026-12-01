"""
Workshop SimplePie KSES Sanitizer (`ws_includes/class_ws_simplepie_sanitize_kses.py`).
Python equivalent of `wp-includes/class-wp-simplepie-sanitize-kses.php`.
"""

from ws_includes.kses import wp_kses_post


class WS_SimplePie_Sanitize_KSES:
    """Sanitizes feed item HTML using Workshop KSES."""

    def sanitize(self, data: str, mime_type: str = "text/html") -> str:
        return wp_kses_post(data)


WP_SimplePie_Sanitize_KSES = WS_SimplePie_Sanitize_KSES
