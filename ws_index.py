"""
Front to the Workshop CMS application (`ws_index.py`).
Python equivalent of WordPress `index.php`.

Tells Workshop to load the active theme and output it via `ws_blog_header`.
"""

from typing import Any, Optional
from ws_blog_header import ws_main

WS_USE_THEMES = True


def render_index(
    path: str = "/",
    query: dict[str, str] | None = None,
    current_user: Optional[dict[str, Any]] = None,
) -> tuple[int, str, str, dict[str, str]]:
    """Front controller entry mirroring WordPress index.php -> wp-blog-header.php."""
    return ws_main(path, query or {}, current_user=current_user, use_themes=WS_USE_THEMES)
