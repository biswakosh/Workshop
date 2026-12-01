"""
Workshop Style Engine (`ws_includes/style_engine/class_ws_style_engine.py`).
Python equivalent of `wp-includes/style-engine/class-wp-style-engine.php`.
"""

from typing import Any


class WS_Style_Engine:
    """Compiles block style attributes (color, spacing, typography, border) into inline CSS and classes."""

    @staticmethod
    def compile_styles(block_styles: dict[str, Any]) -> dict[str, Any]:
        declarations: list[str] = []
        classes: list[str] = []

        color = block_styles.get("color", {})
        if isinstance(color, dict):
            if color.get("text"):
                declarations.append(f"color: {color['text']}")
            if color.get("background"):
                declarations.append(f"background-color: {color['background']}")

        spacing = block_styles.get("spacing", {})
        if isinstance(spacing, dict):
            padding = spacing.get("padding", {})
            if isinstance(padding, dict):
                for side in ("top", "right", "bottom", "left"):
                    if padding.get(side):
                        declarations.append(f"padding-{side}: {padding[side]}")

        typography = block_styles.get("typography", {})
        if isinstance(typography, dict):
            if typography.get("fontSize"):
                declarations.append(f"font-size: {typography['fontSize']}")
            if typography.get("fontWeight"):
                declarations.append(f"font-weight: {typography['fontWeight']}")

        return {
            "css": "; ".join(declarations),
            "classnames": " ".join(classes),
        }


def ws_style_engine_get_styles(block_styles: dict[str, Any]) -> dict[str, Any]:
    return WS_Style_Engine.compile_styles(block_styles)


wp_style_engine_get_styles = ws_style_engine_get_styles
WP_Style_Engine = WS_Style_Engine
