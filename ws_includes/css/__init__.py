"""
Workshop Includes CSS Stylesheets (`ws_includes/css/__init__.py`).
"""

from pathlib import Path

CSS_DIR = Path(__file__).resolve().parent


def get_stylesheet_content(rel_path: str) -> str:
    target = (CSS_DIR / rel_path).resolve()
    if str(target).startswith(str(CSS_DIR)) and target.is_file():
        return target.read_text(encoding="utf-8", errors="ignore")
    return ""


BLOCK_LIBRARY_CSS = get_stylesheet_content("dist/block-library/style.css")
WS_ADMIN_BAR_CSS = get_stylesheet_content("admin-bar.css")
WP_ADMIN_CSS = WS_ADMIN_BAR_CSS
