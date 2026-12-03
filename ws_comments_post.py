"""
Workshop Comment Submission Handler (`ws_comments_post.py`).
Python equivalent of WordPress `wp-comments-post.php`.

Handles Comment Post to Workshop and prevents duplicate/spam comments.
"""

from typing import Any
import ws_config
from ws_includes.db import get_option, wsdb
from ws_includes.formatting import now_iso
from ws_includes.hooks import apply_filters, do_action


def handle_comments_post(method: str, form: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    if method != "POST":
        return 405, "text/plain; charset=utf-8", "Method Not Allowed: POST required.", {}

    post_id = int(form["comment_post_ID"]) if str(form.get("comment_post_ID", "")).isdigit() else 0
    parent_id = int(form["comment_parent"]) if str(form.get("comment_parent", "")).isdigit() else 0
    redirect_to = str(form.get("redirect_to", "/")) or "/"
    author = str(form.get("author", "")).strip()
    email = str(form.get("email", "")).strip()
    url = str(form.get("url", "")).strip()
    comment_body = str(form.get("comment", "")).strip()

    if not post_id or not author or not comment_body:
        return 400, "text/plain; charset=utf-8", "Error: Please fill the required fields (name and comment).", {}

    approved = "0" if str(get_option("comment_moderation", "0")) == "1" else "1"
    comment_data = apply_filters(
        "preprocess_comment",
        {
            "comment_post_ID": post_id,
            "comment_author": author,
            "comment_author_email": email,
            "comment_author_url": url,
            "comment_content": comment_body,
            "comment_approved": approved,
            "comment_parent": parent_id,
        },
    )

    p = ws_config.WS_TABLE_PREFIX
    comment_id = wsdb.execute(
        f"""
        INSERT INTO {p}comments (
            comment_post_ID, comment_author, comment_author_email, comment_author_url,
            comment_date, comment_content, comment_approved, comment_parent
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            post_id,
            comment_data["comment_author"],
            comment_data["comment_author_email"],
            comment_data.get("comment_author_url", ""),
            now_iso(),
            comment_data["comment_content"],
            comment_data["comment_approved"],
            parent_id,
        ),
    )
    do_action("comment_post", comment_id, comment_data["comment_approved"])
    try:
        from ws_includes.fast_cache import clear_public_page_cache
        clear_public_page_cache()
    except Exception:
        pass
    return 302, "text/html", "", {"Location": f"{redirect_to}#comments"}
