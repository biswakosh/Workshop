"""Core Navigation Block (`ws_includes/blocks/navigation.py`)."""
from typing import Any
from ws_includes.nav_menu import wp_nav_menu


def render_block_core_navigation(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    return content or wp_nav_menu({"echo": False}) or '<nav class="ws-block-navigation wp-block-navigation"></nav>'
