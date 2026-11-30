"""
Workshop Feed APIs (`ws_includes/feed.py`).
Python equivalent of WordPress `wp-includes/feed.py`.
"""

from typing import Any
import xml.etree.ElementTree as ET
import ws_config
from ws_includes.db import get_option
from ws_includes.query import WS_Query


def do_feed_rss2(for_comments: bool = False) -> str:
    """Load the RSS2 feed generator."""
    site_title = str(get_option("blogname", "Workshop"))
    site_desc = str(get_option("blogdescription", ""))
    site_url = str(get_option("siteurl", "http://localhost:3000"))
    q = WS_Query(post_type="post", posts_per_page=10)
    rss = ET.Element("rss", {"version": "2.0", "xmlns:content": "http://purl.org/rss/1.0/modules/content/"})
    ch = ET.SubElement(rss, "channel")
    ET.SubElement(ch, "title").text = site_title
    ET.SubElement(ch, "link").text = site_url
    ET.SubElement(ch, "description").text = site_desc
    ET.SubElement(ch, "generator").text = f"Workshop CMS {ws_config.WS_VERSION}"
    for po in q.posts:
        it = ET.SubElement(ch, "item")
        ET.SubElement(it, "title").text = po["post_title"]
        ET.SubElement(it, "link").text = f"{site_url}{po['permalink']}"
        ET.SubElement(it, "description").text = po["excerpt_rendered"]
        ET.SubElement(it, "pubDate").text = po["post_date"]
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(rss, encoding="unicode")
