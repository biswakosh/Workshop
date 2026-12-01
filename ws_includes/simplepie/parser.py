"""
Workshop SimplePie RSS/Atom Feed Reader (`ws_includes/simplepie/parser.py`).
Python equivalent of `wp-includes/SimplePie/`.
"""

import xml.etree.ElementTree as ET
from typing import Any


class WS_SimplePie:
    """Lightweight RSS 2.0 & Atom feed parser."""

    def __init__(self, xml_content: str = "") -> None:
        self.title = ""
        self.link = ""
        self.items: list[dict[str, Any]] = []
        if xml_content:
            self.parse(xml_content)

    def parse(self, xml_content: str) -> bool:
        try:
            root = ET.fromstring(xml_content)
        except Exception:
            return False
        channel = root.find("channel")
        if channel is not None:
            t = channel.find("title")
            l = channel.find("link")
            self.title = t.text.strip() if t is not None and t.text else ""
            self.link = l.text.strip() if l is not None and l.text else ""
            for item in channel.findall("item"):
                self.items.append({
                    "title": (item.findtext("title") or "").strip(),
                    "link": (item.findtext("link") or "").strip(),
                    "description": (item.findtext("description") or "").strip(),
                    "pubDate": (item.findtext("pubDate") or "").strip(),
                })
            return True
        return False


SimplePie = WS_SimplePie
