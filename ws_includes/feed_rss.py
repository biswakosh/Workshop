"""
Workshop RSS 0.92 Feed (`ws_includes/feed_rss.py`).
Python equivalent of `wp-includes/feed-rss.php`.
"""

from ws_includes.feed import do_feed_rss2


def render_feed_rss() -> str:
    return do_feed_rss2()
