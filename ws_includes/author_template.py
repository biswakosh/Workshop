"""
Workshop Author Template Tags (`ws_includes/author_template.py`).
Python equivalent of `wp-includes/author-template.php`.
"""

from ws_includes.formatting import esc_html
from ws_includes.post_template import _current_loop_post
from ws_includes.user import get_userdata


def get_the_author_meta(field: str = "", user_id: int | None = None) -> str:
    uid = user_id or (_current_loop_post.post_author if _current_loop_post else 1)
    u = get_userdata(uid)
    if not u:
        return ""
    if hasattr(u, field):
        return str(getattr(u, field))
    return str(u.get_meta(field, ""))


def the_author_meta(field: str = "", user_id: int | None = None) -> None:
    print(esc_html(get_the_author_meta(field, user_id)), end="")


def get_author_posts_url(author_id: int, author_nicename: str = "") -> str:
    slug = author_nicename
    if not slug:
        u = get_userdata(author_id)
        slug = u.user_nicename if u else str(author_id)
    return f"/author/{slug}/"
