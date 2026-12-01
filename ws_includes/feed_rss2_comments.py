"""
Workshop RSS 2.0 Comments Feed (`ws_includes/feed_rss2_comments.py`).
Python equivalent of `wp-includes/feed-rss2-comments.php`.
"""

from ws_includes.comment import get_comments
from ws_includes.formatting import esc_html
from ws_includes.general_template import get_bloginfo


def render_feed_rss2_comments() -> str:
    comments = get_comments({"status": "approve", "number": 10})
    items = [
        f"<item><title>Comment by {esc_html(c.get('comment_author', 'Anonymous'))}</title>"
        f"<pubDate>{c.get('comment_date', '')}</pubDate>"
        f"<description>{esc_html(c.get('comment_content', ''))}</description></item>"
        for c in comments
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0"><channel>\n'
        f"<title>Comments for {esc_html(get_bloginfo('name'))}</title>\n"
        f"{''.join(items)}\n</channel></rss>"
    )
