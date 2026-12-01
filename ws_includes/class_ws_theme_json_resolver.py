"""
Workshop Theme JSON Resolver (`ws_includes/class_ws_theme_json_resolver.py`).
Python equivalent of `wp-includes/class-wp-theme-json-resolver.php`.
"""

import json
from pathlib import Path
from typing import Any
from ws_includes.theme_json import WS_Theme_JSON


class WS_Theme_JSON_Resolver:
    """Resolves and merges core, block, theme, and user theme.json layers."""

    @staticmethod
    def get_core_data() -> WS_Theme_JSON:
        core_path = Path(__file__).resolve().parent / "theme.json"
        if core_path.is_file():
            try:
                return WS_Theme_JSON(json.loads(core_path.read_text(encoding="utf-8", errors="ignore")))
            except Exception:
                pass
        return WS_Theme_JSON({"version": 3})

    @staticmethod
    def get_theme_data() -> WS_Theme_JSON:
        return WS_Theme_JSON.from_active_theme()

    @classmethod
    def get_merged_data(cls, origin: str = "custom") -> WS_Theme_JSON:
        core = cls.get_core_data().data
        theme = cls.get_theme_data().data
        merged: dict[str, Any] = dict(core)
        for key in ("settings", "styles"):
            c_part = dict(core.get(key, {}))
            t_part = dict(theme.get(key, {}))
            c_part.update(t_part)
            merged[key] = c_part
        return WS_Theme_JSON(merged)


WP_Theme_JSON_Resolver = WS_Theme_JSON_Resolver
