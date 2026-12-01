"""
Workshop Atom Feed Renderer (`ws_includes/feed_atom.py`).
Python equivalent of `wp-includes/feed-atom.php`.
"""

from ws_includes.formatting import esc_html
from ws_includes.general_template import get_bloginfo
from ws_includes.query import WS_Query, get_permalink


def render_feed_atom() -> str:
    q = WS_Query(post_type="post", post_status="publish", posts_per_page=10)
    site_url = get_bloginfo("url")
    entries = []
    for p in q.posts:
        entries.append(
            f"<entry><title>{esc_html(p.get('post_title', ''))}</title>"
            f"<link href=\"{site_url}{get_permalink(p)}\" />"
            f"<updated>{p.get('post_modified', '')}</updated>"
            f"<summary>{esc_html(p.get('excerpt_rendered', ''))}</summary></entry>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"<title>{esc_html(get_bloginfo('name'))}</title>\n"
        f"{''.join(entries)}\n</feed>"
    )
