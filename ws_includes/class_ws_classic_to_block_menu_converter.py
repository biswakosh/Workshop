"""
Workshop Classic to Block Menu Converter (`ws_includes/class_ws_classic_to_block_menu_converter.py`).
Python equivalent of `wp-includes/class-wp-classic-to-block-menu-converter.php`.
"""

import json
from typing import Any
from ws_includes.nav_menu import wp_get_nav_menu_items


class WS_Classic_To_Block_Menu_Converter:
    """Converts a classic navigation menu into serialized Gutenberg navigation-link blocks."""

    @staticmethod
    def convert(menu: int | str) -> str:
        items = wp_get_nav_menu_items(menu)
        blocks: list[str] = []
        for item in items:
            attrs = json.dumps({"label": item.get("title", ""), "url": item.get("url", "#")})
            blocks.append(f"<!-- wp:navigation-link {attrs} /-->")
        return "\n".join(blocks)


WP_Classic_To_Block_Menu_Converter = WS_Classic_To_Block_Menu_Converter
