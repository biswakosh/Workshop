"""
Workshop Global Styles and Settings API (`ws_includes/global_styles_and_settings.py`).
Python equivalent of `wp-includes/global-styles-and-settings.php`.
"""

from typing import Any
from ws_includes.theme_json import WS_Theme_JSON


def ws_get_global_settings(path: list[str] | None = None) -> Any:
    settings = WS_Theme_JSON.from_active_theme().get_settings()
    if not path:
        return settings
    cur: Any = settings
    for key in path:
        if isinstance(cur, dict) and key in cur:
            cur = cur[key]
        else:
            return None
    return cur


def ws_get_global_styles(path: list[str] | None = None) -> Any:
    styles = WS_Theme_JSON.from_active_theme().get_styles()
    if not path:
        return styles
    cur: Any = styles
    for key in path:
        if isinstance(cur, dict) and key in cur:
            cur = cur[key]
        else:
            return None
    return cur


def ws_get_global_stylesheet(types: list[str] | None = None) -> str:
    tj = WS_Theme_JSON.from_active_theme()
    styles = tj.get_styles()
    color = styles.get("color", {})
    rules: list[str] = []
    if color.get("background"):
        rules.append(f"background-color: {color['background']};")
    if color.get("text"):
        rules.append(f"color: {color['text']};")
    return f"body {{ {' '.join(rules)} }}" if rules else ""


wp_get_global_settings = ws_get_global_settings
wp_get_global_styles = ws_get_global_styles
wp_get_global_stylesheet = ws_get_global_stylesheet
