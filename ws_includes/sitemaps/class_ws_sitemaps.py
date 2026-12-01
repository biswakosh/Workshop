"""
Workshop Sitemaps Subsystem (`ws_includes/sitemaps/class_ws_sitemaps.py`).
Python equivalent of `wp-includes/sitemaps/class-wp-sitemaps.php`.
"""

import xml.etree.ElementTree as ET
from ws_includes.db import get_option
from ws_includes.query import WS_Query


class WS_Sitemaps:
    """Generates XML sitemaps for posts, pages, and taxonomies."""

    def render_urlset(self, post_types: tuple[str, ...] = ("post", "page")) -> str:
        site_url = str(get_option("siteurl", "http://localhost:3000")).rstrip("/")
        urlset = ET.Element("urlset", {"xmlns": "http://www.sitemaps.org/schemas/sitemap/0.9"})
        u_home = ET.SubElement(urlset, "url")
        ET.SubElement(u_home, "loc").text = f"{site_url}/"
        for ptype in post_types:
            for po in WS_Query(post_type=ptype, posts_per_page=100).posts:
                u = ET.SubElement(urlset, "url")
                ET.SubElement(u, "loc").text = f"{site_url}{po['permalink']}"
                ET.SubElement(u, "lastmod").text = (po.get("post_modified") or "")[:10]
        return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(urlset, encoding="unicode")


WP_Sitemaps = WS_Sitemaps
