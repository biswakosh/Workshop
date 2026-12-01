"""Font Face CSS Generator (`ws_includes/fonts/class_ws_font_face.py`)."""
from typing import Any


class WS_Font_Face:
    """Generates @font-face CSS declarations for theme.json font families."""

    def generate_and_print(self, fonts: list[dict[str, Any]]) -> str:
        rules: list[str] = []
        for f in fonts:
            family = f.get("fontFamily", "")
            src = f.get("src", "")
            if family and src:
                rules.append(f"@font-face {{ font-family: '{family}'; src: url('{src}'); font-display: swap; }}")
        return "\n".join(rules)


WP_Font_Face = WS_Font_Face
