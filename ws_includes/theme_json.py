"""
Workshop Theme JSON & Global Styles (`ws_includes/theme_json.py`).
Python equivalent of `wp-includes/class-wp-theme-json.php` & `global-styles-and-settings.php`.
"""

import json
from pathlib import Path
from typing import Any
import ws_config
from ws_includes.db import get_option


class WS_Theme_JSON:
    """Parses theme.json and exposes global styles and palette tokens."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        self.data = data or {}

    @classmethod
    def from_active_theme(cls) -> "WS_Theme_JSON":
        slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
        tj = ws_config.WS_THEMES_DIR / slug / "theme.json"
        if tj.is_file():
            try:
                return cls(json.loads(tj.read_text(encoding="utf-8", errors="ignore")))
            except Exception:
                pass
        return cls({})

    def get_settings(self) -> dict[str, Any]:
        return dict(self.data.get("settings", {}))

    def get_styles(self) -> dict[str, Any]:
        return dict(self.data.get("styles", {}))


WP_Theme_JSON = WS_Theme_JSON
