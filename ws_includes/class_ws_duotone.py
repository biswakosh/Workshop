"""
Workshop Duotone SVG Filter Engine (`ws_includes/class_ws_duotone.py`).
Python equivalent of `wp-includes/class-wp-duotone.php`.
"""

from typing import Any


class WS_Duotone:
    """Generates duotone SVG filter definitions and CSS variables for image blocks."""

    @staticmethod
    def get_filter_id(slug: str) -> str:
        return f"ws-duotone-{slug}"

    @staticmethod
    def render_duotone_svg(filter_id: str, colors: list[str]) -> str:
        if len(colors) < 2:
            return ""
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 0 0" width="0" height="0" '
            f'focusable="false" role="none" style="visibility:hidden;position:absolute;left:-9999px;overflow:hidden;">'
            f'<defs><filter id="{filter_id}"><feColorMatrix color-interpolation-filters="sRGB" type="matrix" '
            f'values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0" /></filter></defs></svg>'
        )


WP_Duotone = WS_Duotone
