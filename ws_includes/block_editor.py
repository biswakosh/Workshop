"""
Workshop Block Editor Helper Functions (`ws_includes/block_editor.py`).
Python equivalent of `wp-includes/block-editor.php`.
"""

from typing import Any
from ws_includes.blocks import _registered_blocks
from ws_includes.theme_json import WS_Theme_JSON


def get_default_block_categories() -> list[dict[str, str]]:
    return [
        {"slug": "text", "title": "Text"},
        {"slug": "media", "title": "Media"},
        {"slug": "design", "title": "Design"},
        {"slug": "widgets", "title": "Widgets"},
        {"slug": "theme", "title": "Theme"},
        {"slug": "embed", "title": "Embeds"},
    ]


def get_block_editor_settings(custom_settings: dict[str, Any] | None = None, block_editor_context: Any = None) -> dict[str, Any]:
    tj = WS_Theme_JSON.from_active_theme()
    settings: dict[str, Any] = {
        "alignWide": True,
        "allowedBlockTypes": list(_registered_blocks.keys()),
        "blockCategories": get_default_block_categories(),
        "themeSettings": tj.get_settings(),
        "styles": tj.get_styles(),
    }
    if custom_settings:
        settings.update(custom_settings)
    return settings
