"""
Workshop Comment Template Tags (`ws_includes/comment_template.py`).
Python equivalent of WordPress `wp-includes/comment-template.php`.
"""

from typing import Any
from ws_includes.class_ws_comment import WS_Comment
from ws_includes.comment import comments_open, get_comments
from ws_includes.formatting import esc_attr, esc_html, format_date

_current_comment: WS_Comment | None = None


def comment_ID() -> None:
    """Display the comment ID."""
    if _current_comment:
        print(_current_comment.comment_ID, end="")


def comment_author() -> None:
    """Display the comment author."""
    if _current_comment:
        print(esc_html(_current_comment.comment_author), end="")


def comment_date(format: str = "%B %d, %Y") -> None:
    """Display the comment date."""
    if _current_comment:
        print(esc_html(format_date(_current_comment.comment_date, format)), end="")


def comment_time(format: str = "%H:%M") -> None:
    """Display the comment time."""
    if _current_comment:
        print(esc_html(format_date(_current_comment.comment_date, format)), end="")


def comment_text() -> None:
    """Display the comment text."""
    if _current_comment:
        print(esc_html(_current_comment.comment_content), end="")


def comment_form(args: dict[str, Any] | None = None, post_id: int | None = None) -> str:
    """Output a complete comment form."""
    from ws_includes.post_template import get_the_ID
    pid = post_id or get_the_ID()
    if not pid or not comments_open(pid):
        return ""

    html = f"""
    <div id="respond" class="comment-respond" style="margin-top:2rem;">
      <h3 id="reply-title" class="comment-reply-title">Leave a Reply</h3>
      <form action="/ws-comments-post" method="post" id="commentform" class="comment-form" style="display:grid;gap:12px;max-width:540px;">
        <input type="hidden" name="comment_post_ID" value="{pid}" />
        <div>
          <label style="display:block;margin-bottom:4px;font-weight:500;">Comment</label>
          <textarea name="comment" cols="45" rows="5" required style="width:100%;padding:8px 12px;border:1px solid #cbd5e1;border-radius:6px;"></textarea>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
          <div>
            <label style="display:block;margin-bottom:4px;font-weight:500;">Name *</label>
            <input type="text" name="author" required style="width:100%;padding:8px 12px;border:1px solid #cbd5e1;border-radius:6px;" />
          </div>
          <div>
            <label style="display:block;margin-bottom:4px;font-weight:500;">Email *</label>
            <input type="email" name="email" required style="width:100%;padding:8px 12px;border:1px solid #cbd5e1;border-radius:6px;" />
          </div>
        </div>
        <p class="form-submit" style="margin:4px 0 0;">
          <input type="submit" id="submit" class="submit" value="Post Comment" style="background:#0f172a;color:#fff;padding:8px 16px;border:none;border-radius:6px;cursor:pointer;font-weight:600;" />
        </p>
      </form>
    </div>
    """
    return html


def comments_template(file: str = "", separate_comments: bool = False) -> str:
    """Render comments area for the current post."""
    from ws_includes.post_template import get_the_ID
    pid = get_the_ID()
    if not pid:
        return ""
    comments = get_comments({"post_id": pid, "status": "1"})
    lis = "".join(
        f'<li class="comment" style="padding:12px 0;border-bottom:1px solid #e2e8f0;list-style:none;">'
        f'<div class="comment-meta"><strong>{esc_html(c.comment_author)}</strong> <span style="opacity:0.6;font-size:0.85em;">· {esc_html(format_date(c.comment_date))}</span></div>'
        f'<div class="comment-content" style="margin-top:6px;">{esc_html(c.comment_content)}</div>'
        f'</li>'
        for c in comments
    )
    if not lis:
        lis = '<li style="list-style:none;color:#64748b;padding:12px 0;">No comments yet.</li>'

    html = f"""
    <section id="comments" class="comments-area" style="margin-top:2.5rem;border-top:1px solid #e2e8f0;padding-top:1.5rem;">
      <h3 class="comments-title">Comments ({len(comments)})</h3>
      <ol class="comment-list" style="padding:0;margin:1rem 0;">{lis}</ol>
      {comment_form(post_id=pid)}
    </section>
    """
    return html
