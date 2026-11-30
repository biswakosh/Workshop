"""
Workshop SEO & OpenGraph Pack — Native Python Plugin for Workshop CMS.
Automatically injects clean OpenGraph & social sharing meta tags via `ws_head`.
"""

from ws_includes.db import get_option
from ws_includes.formatting import esc_attr
from ws_includes.hooks import add_action

PLUGIN_META = {
    "name": "Workshop SEO & OpenGraph",
    "version": "1.0.0",
    "author": "Workshop Core Team",
    "description": "Adds OpenGraph, Twitter card, and canonical generator tags to your Workshop site using native Python hooks.",
}


def _render_seo_meta() -> str:
    title = esc_attr(get_option("blogname", "Workshop"))
    desc = esc_attr(get_option("blogdescription", ""))
    return (
        f'<meta property="og:site_name" content="{title}" />\n'
        f'<meta property="og:description" content="{desc}" />\n'
        f'<meta name="generator" content="Workshop CMS (Python)" />'
    )


def register() -> None:
    add_action("ws_head", _render_seo_meta)
