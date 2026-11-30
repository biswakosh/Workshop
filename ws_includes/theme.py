"""
Workshop Theme API (`ws_includes/theme.py`).
Python equivalent of WordPress `wp-includes/theme.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.class_ws_theme import WS_Theme
from ws_includes.db import get_option, update_option
from ws_includes.hooks import ws_enqueue_script as _ws_enqueue_script, ws_enqueue_style as _ws_enqueue_style

_theme_features: dict[str, Any] = {
    "title-tag": True,
    "post-thumbnails": True,
    "responsive-embeds": True,
    "editor-styles": True,
    "html5": ["search-form", "comment-form", "comment-list", "gallery", "caption", "style", "script"],
    "automatic-feed-links": True,
    "custom-logo": True,
}


def wp_get_theme(stylesheet: str | None = None) -> WS_Theme:
    """Retrieve a WS_Theme object for a theme."""
    slug = stylesheet or str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    return WS_Theme(slug)


def wp_get_themes() -> dict[str, WS_Theme]:
    """Retrieve a list of all available themes."""
    res: dict[str, WS_Theme] = {}
    if ws_config.WS_THEMES_DIR.is_dir():
        for d in ws_config.WS_THEMES_DIR.iterdir():
            if d.is_dir():
                res[d.name] = WS_Theme(d.name)
    return res


def get_template_directory() -> str:
    """Retrieve absolute path to active theme's directory."""
    theme = wp_get_theme()
    return theme.get_template_directory()


def get_template_directory_uri() -> str:
    """Retrieve URI to active theme's directory."""
    theme = wp_get_theme()
    return theme.get_template_directory_uri()


def get_stylesheet_directory() -> str:
    """Retrieve absolute path to active child/current theme stylesheet directory."""
    theme = wp_get_theme()
    return theme.get_stylesheet_directory()


def get_stylesheet_directory_uri() -> str:
    """Retrieve URI to active child/current theme stylesheet directory."""
    theme = wp_get_theme()
    return theme.get_stylesheet_directory_uri()


def wp_enqueue_style(handle: str, src: str = "", deps: list[str] | None = None, ver: str | bool = False, media: str = "all") -> None:
    """Enqueue a CSS stylesheet."""
    _ws_enqueue_style(handle, src, deps=deps, ver=ver, media=media)


def wp_register_style(handle: str, src: str, deps: list[str] | None = None, ver: str | bool = False, media: str = "all") -> None:
    """Register a CSS stylesheet."""
    _ws_enqueue_style(handle, src, deps=deps, ver=ver, media=media)


def wp_enqueue_script(handle: str, src: str = "", deps: list[str] | None = None, ver: str | bool = False, in_footer: bool = False) -> None:
    """Enqueue a script."""
    _ws_enqueue_script(handle, src, deps=deps, ver=ver, in_footer=in_footer)


def wp_register_script(handle: str, src: str, deps: list[str] | None = None, ver: str | bool = False, in_footer: bool = False) -> None:
    """Register a script."""
    _ws_enqueue_script(handle, src, deps=deps, ver=ver, in_footer=in_footer)


def add_theme_support(feature: str, *args: Any) -> None:
    """Register theme support for a given feature."""
    _theme_features[feature] = args[0] if args else True


def current_theme_supports(feature: str, *args: Any) -> bool:
    """Check if current theme supports a given feature."""
    return feature in _theme_features


def get_theme_mod(name: str, default_val: Any = False) -> Any:
    """Retrieve theme modification value for the active theme."""
    theme_slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    mods = get_option(f"theme_mods_{theme_slug}", {})
    if not isinstance(mods, dict):
        mods = {}
    return mods.get(name, default_val)


def set_theme_mod(name: str, value: Any) -> None:
    """Update theme modification value for the active theme."""
    theme_slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    mods = get_option(f"theme_mods_{theme_slug}", {})
    if not isinstance(mods, dict):
        mods = {}
    mods[name] = value
    update_option(f"theme_mods_{theme_slug}", mods)


def remove_theme_mod(name: str) -> None:
    """Remove theme modification value for the active theme."""
    theme_slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    mods = get_option(f"theme_mods_{theme_slug}", {})
    if isinstance(mods, dict) and name in mods:
        del mods[name]
        update_option(f"theme_mods_{theme_slug}", mods)
