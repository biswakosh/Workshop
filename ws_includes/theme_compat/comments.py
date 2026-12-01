"""Theme Compat Comments Fallback (`ws_includes/theme_compat/comments.py`)."""
from ws_includes.comment_template import comments_template


def render_comments() -> str:
    return comments_template()
