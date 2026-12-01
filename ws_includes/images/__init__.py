"""
Workshop Includes Media Assets (`ws_includes/images/__init__.py`).
"""

from pathlib import Path

IMAGES_DIR = Path(__file__).resolve().parent
WS_LOGO_SVG = (IMAGES_DIR / "ws-logo.svg").read_text(encoding="utf-8") if (IMAGES_DIR / "ws-logo.svg").exists() else ""
DASHICONS_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M10 2a8 8 0 100 16 8 8 0 000-16z"/></svg>'
