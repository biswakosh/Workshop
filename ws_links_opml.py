"""
Workshop Links OPML Exporter (`ws_links_opml.py`).
Python equivalent of WordPress `wp-links-opml.php`.

Outputs the OPML XML format for getting the links defined in Workshop Links Manager.
"""

import xml.etree.ElementTree as ET
import ws_config
from ws_includes.db import get_option, wsdb
from ws_includes.formatting import now_iso


def handle_links_opml() -> tuple[int, str, str, dict[str, str]]:
    site_title = str(get_option("blogname", "Workshop"))
    p = ws_config.WS_TABLE_PREFIX
    links = wsdb.query(f"SELECT * FROM {p}links WHERE link_visible = 'Y' ORDER BY link_name ASC")

    opml = ET.Element("opml", {"version": "1.0"})
    head = ET.SubElement(opml, "head")
    ET.SubElement(head, "title").text = f"Links for {site_title}"
    ET.SubElement(head, "dateCreated").text = now_iso()
    body = ET.SubElement(opml, "body")
    outline = ET.SubElement(body, "outline", {"type": "category", "title": "Blogroll"})
    for lk in links:
        ET.SubElement(
            outline,
            "outline",
            {
                "text": lk["link_name"],
                "type": "link",
                "xmlUrl": lk["link_url"],
                "htmlUrl": lk["link_url"],
                "updated": lk.get("link_updated", ""),
            },
        )
    xml_out = f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- generator="Workshop CMS/{ws_config.WS_VERSION}" -->\n' + ET.tostring(
        opml, encoding="unicode"
    )
    return 200, "text/xml; charset=utf-8", xml_out, {}
