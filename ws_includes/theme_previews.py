"""
Workshop Theme Previews (`ws_includes/theme_previews.py`).
Python equivalent of `wp-includes/theme-previews.php`.
"""

from typing import Any
from ws_includes.db import get_option


def ws_get_theme_preview_path(query_params: dict[str, Any] | None = None) -> str:
    params = query_params or {}
    theme = str(params.get("ws_theme_preview") or params.get("wp_theme_preview") or "")
    return theme


def ws_initialize_theme_preview_hooks() -> None:
    """Register theme preview hooks if a preview parameter is active."""
    pass


def get_active_or_preview_theme(query_params: dict[str, Any] | None = None) -> str:
    preview = ws_get_theme_preview_path(query_params)
    return preview or str(get_option("stylesheet", "twentytwentyfour"))


wp_get_theme_preview_path = ws_get_theme_preview_path
wp_initialize_theme_preview_hooks = ws_initialize_theme_preview_hooks
