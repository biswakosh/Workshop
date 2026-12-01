"""
Workshop RDF 1.0 Feed (`ws_includes/feed_rdf.py`).
Python equivalent of `wp-includes/feed-rdf.php`.
"""

from ws_includes.formatting import esc_html
from ws_includes.general_template import get_bloginfo
from ws_includes.query import WS_Query, get_permalink


def render_feed_rdf() -> str:
    q = WS_Query(post_type="post", post_status="publish", posts_per_page=10)
    site_url = get_bloginfo("url")
    items = [
        f"<item rdf:about=\"{site_url}{get_permalink(p)}\"><title>{esc_html(p.get('post_title', ''))}</title>"
        f"<link>{site_url}{get_permalink(p)}</link>"
        f"<description>{esc_html(p.get('excerpt_rendered', ''))}</description></item>"
        for p in q.posts
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/">\n'
        f"<channel><title>{esc_html(get_bloginfo('name'))}</title><link>{site_url}</link></channel>\n"
        f"{''.join(items)}\n</rdf:RDF>"
    )
