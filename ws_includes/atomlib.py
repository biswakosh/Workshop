"""
Workshop Atom Syndication Library (`ws_includes/atomlib.py`).
Python equivalent of `wp-includes/atomlib.php`.
"""

import xml.etree.ElementTree as ET
from typing import Any


class AtomParser:
    """Simple Atom feed parser using xml.etree.ElementTree."""

    def __init__(self) -> None:
        self.feed: dict[str, Any] = {}
        self.entries: list[dict[str, Any]] = []

    def parse(self, xml_content: str) -> dict[str, Any]:
        root = ET.fromstring(xml_content)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        title_el = root.find("atom:title", ns) or root.find("title")
        self.feed = {"title": title_el.text if title_el is not None else ""}
        self.entries = []
        for entry in root.findall("atom:entry", ns) or root.findall("entry"):
            et = entry.find("atom:title", ns) or entry.find("title")
            el = entry.find("atom:link", ns) or entry.find("link")
            self.entries.append({
                "title": et.text if et is not None else "",
                "link": el.attrib.get("href", "") if el is not None else "",
            })
        return {"feed": self.feed, "entries": self.entries}
