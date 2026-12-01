"""
Workshop Atom Comments Feed (`ws_includes/feed_atom_comments.py`).
Python equivalent of `wp-includes/feed-atom-comments.php`.
"""

from ws_includes.comment import get_comments
from ws_includes.formatting import esc_html
from ws_includes.general_template import get_bloginfo


def render_feed_atom_comments() -> str:
    comments = get_comments({"status": "approve", "number": 10})
    entries = [
        f"<entry><title>Comment by {esc_html(c.get('comment_author', 'Anonymous'))}</title>"
        f"<updated>{c.get('comment_date', '')}</updated>"
        f"<summary>{esc_html(c.get('comment_content', ''))}</summary></entry>"
        for c in comments
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"<title>Comments on {esc_html(get_bloginfo('name'))}</title>\n"
        f"{''.join(entries)}\n</feed>"
    )
