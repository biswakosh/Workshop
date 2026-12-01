"""
Workshop oEmbed REST Controller (`ws_includes/class_ws_oembed_controller.py`).
Python equivalent of `wp-includes/class-wp-oembed-controller.php`.
"""

from typing import Any
from ws_includes.embed import wp_oembed_get


class WS_oEmbed_Controller:
    """Provides oEmbed endpoints for Workshop posts and URLs."""

    @staticmethod
    def get_item(url: str, maxwidth: int = 600) -> dict[str, Any]:
        html = wp_oembed_get(url, {"width": maxwidth})
        return {
            "version": "1.0",
            "provider_name": "Workshop",
            "type": "rich",
            "width": maxwidth,
            "html": html,
        }


WP_oEmbed_Controller = WS_oEmbed_Controller
