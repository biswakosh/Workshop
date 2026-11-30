"""
Workshop Trackback Endpoint (`ws_trackback.py`).
Python equivalent of WordPress `wp-trackback.php`.

Handles Trackbacks and Pingbacks sent to Workshop posts.
"""

from typing import Any
import ws_config
from ws_includes.db import wsdb
from ws_includes.formatting import esc_html, now_iso
from ws_includes.hooks import do_action
from ws_includes.query import get_post_by_id


def _trackback_response(error: int = 0, message: str = "") -> tuple[int, str, str, dict[str, str]]:
    err_msg = f"\n\t<message>{esc_html(message)}</message>" if message else ""
    xml_out = f'<?xml version="1.0" encoding="utf-8"?>\n<response>\n\t<error>{error}</error>{err_msg}\n</response>'
    return 200, "text/xml; charset=utf-8", xml_out, {}


def handle_trackback(method: str, query: dict[str, str], form: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    tb_id_raw = query.get("p") or form.get("tb_id") or ""
    if not str(tb_id_raw).isdigit():
        return _trackback_response(1, "I really need an ID for this to work.")

    post_id = int(tb_id_raw)
    post = get_post_by_id(post_id)
    if not post or post.get("ping_status", "open") != "open":
        return _trackback_response(1, "Sorry, trackbacks are closed for this item.")

    tb_url = str(form.get("url", "")).strip()
    if not tb_url:
        return _trackback_response(1, "Missing trackback URL.")

    title = str(form.get("title", "")).strip() or tb_url
    excerpt = str(form.get("excerpt", "")).strip()
    blog_name = str(form.get("blog_name", "")).strip() or "External Site"

    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(
        f"""
        INSERT INTO {p}comments (
            comment_post_ID, comment_author, comment_author_url,
            comment_date, comment_content, comment_approved, comment_type
        ) VALUES (?, ?, ?, ?, ?, '0', 'trackback')
        """,
        (post_id, blog_name, tb_url, now_iso(), f"<strong>{esc_html(title)}</strong>\n\n{esc_html(excerpt)}"),
    )
    do_action("trackback_post", post_id, tb_url)
    return _trackback_response(0)
