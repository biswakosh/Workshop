"""
Workshop Embed & Robots & Multisite Core Utilities (`ws_includes/embed.py`).
Python equivalent of `wp-includes/embed.php`, `oembed.php`, and `robots-template.php`.
"""

from ws_includes.db import get_option


def wp_oembed_get(url: str, args: dict | None = None) -> str:
    if not url:
        return ""
    return f'<div class="ws-embed"><a href="{url}">{url}</a></div>'


def wp_robots() -> dict[str, bool]:
    if str(get_option("blog_public", "1")) == "0":
        return {"noindex": True, "nofollow": True}
    return {"max-image-preview:large": True}


def get_bookmark(bookmark_id: int) -> dict | None:
    import ws_config
    from ws_includes.db import wsdb
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.get_row(f"SELECT * FROM {p}links WHERE link_id = ?", (bookmark_id,))
