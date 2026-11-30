"""
Workshop Comment Core APIs (`ws_includes/comment.py`).
Python equivalent of WordPress `wp-includes/comment.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.class_ws_comment import WS_Comment
from ws_includes.db import wsdb
from ws_includes.formatting import now_iso
from ws_includes.hooks import apply_filters, do_action


def get_comment(comment: int | WS_Comment | dict[str, Any] | None = None, output: str = "OBJECT") -> Optional[Any]:
    """Retrieve comment data given a comment ID or comment object."""
    if comment is None:
        return None
    if isinstance(comment, WS_Comment):
        c_obj = comment
    elif isinstance(comment, dict):
        c_obj = WS_Comment(comment)
    elif str(comment).isdigit():
        c_obj = WS_Comment.get_instance(int(comment))
    else:
        return None

    if not c_obj:
        return None
    if output == "ARRAY_A":
        return c_obj.to_dict()
    return c_obj


def get_comments(args: dict[str, Any] | None = None) -> list[WS_Comment]:
    """Retrieve a list of comments based on query parameters."""
    params = dict(args or {})
    p = ws_config.WS_TABLE_PREFIX
    where_parts = ["1=1"]
    vals: list[Any] = []

    if "post_id" in params and str(params["post_id"]).isdigit():
        where_parts.append("comment_post_ID = ?")
        vals.append(int(params["post_id"]))

    if "status" in params and params["status"] != "all":
        where_parts.append("comment_approved = ?")
        vals.append(str(params["status"]))
    elif "approved" in params:
        where_parts.append("comment_approved = '1'")

    limit = int(params.get("number", 50))
    sql = f"SELECT * FROM {p}comments WHERE {' AND '.join(where_parts)} ORDER BY comment_ID DESC LIMIT {limit}"
    rows = wsdb.query(sql, tuple(vals))
    return [WS_Comment(r) for r in rows]


def wp_insert_comment(commentdata: dict[str, Any]) -> int:
    """Insert a comment into the database."""
    commentdata = apply_filters("preprocess_comment", commentdata)
    p = ws_config.WS_TABLE_PREFIX
    post_id = int(commentdata.get("comment_post_ID", 0))
    author = str(commentdata.get("comment_author", "Anonymous")).strip()
    email = str(commentdata.get("comment_author_email", "")).strip()
    url = str(commentdata.get("comment_author_url", "")).strip()
    content = str(commentdata.get("comment_content", "")).strip()
    approved = str(commentdata.get("comment_approved", "1"))
    parent = int(commentdata.get("comment_parent", 0))
    user_id = int(commentdata.get("user_id", 0))
    now = now_iso()

    cid = wsdb.execute(
        f"""
        INSERT INTO {p}comments (
            comment_post_ID, comment_author, comment_author_email, comment_author_url,
            comment_date, comment_date_gmt, comment_content, comment_approved,
            comment_parent, user_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (post_id, author, email, url, now, now, content, approved, parent, user_id),
    )
    # Recount comments on post
    wsdb.execute(
        f"UPDATE {p}posts SET comment_count = (SELECT COUNT(*) FROM {p}comments WHERE comment_post_ID = ? AND comment_approved = '1') WHERE ID = ?",
        (post_id, post_id),
    )
    do_action("comment_post", cid, approved == "1", commentdata)
    return cid


def wp_update_comment(commentdata: dict[str, Any]) -> bool:
    """Update an existing comment in the database."""
    cid = int(commentdata.get("comment_ID", 0))
    if not cid:
        return False
    p = ws_config.WS_TABLE_PREFIX
    content = str(commentdata.get("comment_content", ""))
    approved = str(commentdata.get("comment_approved", "1"))
    wsdb.execute(
        f"UPDATE {p}comments SET comment_content = ?, comment_approved = ? WHERE comment_ID = ?",
        (content, approved, cid),
    )
    do_action("edit_comment", cid)
    return True


def wp_delete_comment(comment_id: int, force_delete: bool = False) -> bool:
    """Trash or delete a comment."""
    p = ws_config.WS_TABLE_PREFIX
    c = get_comment(comment_id)
    if not c:
        return False
    if not force_delete and c.comment_approved != "trash":
        wsdb.execute(f"UPDATE {p}comments SET comment_approved = 'trash' WHERE comment_ID = ?", (comment_id,))
    else:
        wsdb.execute(f"DELETE FROM {p}comments WHERE comment_ID = ?", (comment_id,))
    # Update post count
    wsdb.execute(
        f"UPDATE {p}posts SET comment_count = (SELECT COUNT(*) FROM {p}comments WHERE comment_post_ID = ? AND comment_approved = '1') WHERE ID = ?",
        (c.comment_post_ID, c.comment_post_ID),
    )
    do_action("deleted_comment", comment_id)
    return True


def wp_count_comments(post_id: int = 0) -> dict[str, int]:
    """Retrieve the total count of comments for a site or post."""
    p = ws_config.WS_TABLE_PREFIX
    if post_id:
        total = wsdb.get_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_post_ID = ? AND comment_approved = '1'", (post_id,)) or 0
        moderated = wsdb.get_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_post_ID = ? AND comment_approved = '0'", (post_id,)) or 0
    else:
        total = wsdb.get_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved = '1'") or 0
        moderated = wsdb.get_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved = '0'") or 0
    return {"approved": total, "moderated": moderated, "total_comments": total + moderated}


def comments_open(post_id: int | None = None) -> bool:
    """Determine whether the current post is open for comments."""
    from ws_includes.post import get_post
    p = get_post(post_id)
    if not p:
        return False
    return p.comment_status == "open"


def pings_open(post_id: int | None = None) -> bool:
    """Determine whether the current post is open for pings."""
    from ws_includes.post import get_post
    p = get_post(post_id)
    return p.ping_status == "open" if p else False
