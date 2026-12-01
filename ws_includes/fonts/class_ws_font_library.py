"""
Workshop Font Library Subsystem (`ws_includes/fonts/class_ws_font_library.py`).
Python equivalent of `wp-includes/fonts/class-wp-font-library.php`.
"""

from pathlib import Path
from typing import Any
import ws_config
from ws_compat.theme_engine import get_theme_fonts
from ws_includes.db import get_option


class WS_Font_Library:
    """Manages registered font collections and installed font files."""

    def __init__(self) -> None:
        self.collections: dict[str, dict[str, Any]] = {
            "google-fonts": {"name": "Google Fonts", "description": "Curated web typography."}
        }

    def register_font_collection(self, slug: str, args: dict[str, Any]) -> None:
        self.collections[slug] = dict(args)

    def get_font_collections(self) -> dict[str, dict[str, Any]]:
        return dict(self.collections)

    def list_installed_fonts(self) -> list[dict[str, Any]]:
        active = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
        fonts = list(get_theme_fonts(active))
        fonts_dir = ws_config.WS_CONTENT_DIR / "fonts"
        if fonts_dir.is_dir():
            for f in sorted(fonts_dir.iterdir()):
                if f.is_file():
                    fonts.append({
                        "name": f.stem,
                        "fontFamily": f.stem,
                        "faces": 1,
                        "source": f"/ws-content/fonts/{f.name}",
                    })
        return fonts


WP_Font_Library = WS_Font_Library
