"""
Workshop Includes JavaScript Assets (`ws_includes/js/__init__.py`).
"""

from pathlib import Path

JS_DIR = Path(__file__).resolve().parent


def get_script_content(rel_path: str) -> str:
    target = (JS_DIR / rel_path).resolve()
    if str(target).startswith(str(JS_DIR)) and target.is_file():
        return target.read_text(encoding="utf-8", errors="ignore")
    return ""


WS_API_FETCH_JS = get_script_content("ws-api-fetch.js")
WS_EMBED_JS = get_script_content("ws-embed.js")
JQUERY_JS = get_script_content("jquery/jquery.js")
WP_EMBED_JS = WS_EMBED_JS
