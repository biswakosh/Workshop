"""
Workshop Legacy RSS Reader (`ws_includes/rss.py`).
Python equivalent of `wp-includes/rss.php` (MagpieRSS legacy wrapper).
"""

from ws_includes.simplepie import SimplePie


class MagpieRSS:
    """Deprecated MagpieRSS compatibility wrapper delegating to SimplePie."""

    def __init__(self, xml_or_url: str) -> None:
        self.sp = SimplePie()
        self.sp.set_feed_url(xml_or_url)
        self.items = self.sp.get_items()


def fetch_rss(url: str) -> MagpieRSS:
    return MagpieRSS(url)
