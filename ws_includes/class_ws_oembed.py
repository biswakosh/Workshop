"""
Workshop oEmbed Client (`ws_includes/class_ws_oembed.py`).
Python equivalent of `wp-includes/class-wp-oembed.php`.
"""

from typing import Any
from ws_includes.embed import wp_oembed_get


class WS_oEmbed:
    """oEmbed discovery and provider resolution class."""

    def __init__(self) -> None:
        self.providers: dict[str, tuple[str, bool]] = {
            "#https?://(www\\.)?youtube\\.com/watch.*#i": ("https://www.youtube.com/oembed", True),
            "#https?://youtu\\.be/.*#i": ("https://www.youtube.com/oembed", True),
            "#https?://vimeo\\.com/.*#i": ("https://vimeo.com/api/oembed.json", True),
        }

    def get_html(self, url: str, args: dict[str, Any] | None = None) -> str:
        return wp_oembed_get(url, args)


WP_oEmbed = WS_oEmbed
