"""
Workshop HTML API Tag Processor (`ws_includes/html_api/class_ws_html_tag_processor.py`).
Python equivalent of `wp-includes/html-api/class-wp-html-tag-processor.php`.
"""

import re
from typing import Any


class WS_HTML_Tag_Processor:
    """Safe HTML attribute & class inspector/mutator."""

    def __init__(self, html: str) -> None:
        self.html = html
        self._tags = list(re.finditer(r"<([a-zA-Z0-9:-]+)([^>]*)>", html))
        self._cursor = -1

    def next_tag(self, query: dict[str, Any] | str | None = None) -> bool:
        target = query.get("tag_name") if isinstance(query, dict) else query
        while self._cursor + 1 < len(self._tags):
            self._cursor += 1
            m = self._tags[self._cursor]
            if not target or m.group(1).lower() == str(target).lower():
                return True
        return False

    def get_tag(self) -> str | None:
        if 0 <= self._cursor < len(self._tags):
            return self._tags[self._cursor].group(1).upper()
        return None

    def get_attribute(self, name: str) -> str | None:
        if not (0 <= self._cursor < len(self._tags)):
            return None
        attrs_raw = self._tags[self._cursor].group(2)
        m = re.search(rf'\b{re.escape(name)}\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', attrs_raw, re.IGNORECASE)
        if m:
            return m.group(1) if m.group(1) is not None else m.group(2)
        return None

    def add_class(self, class_name: str) -> bool:
        if not (0 <= self._cursor < len(self._tags)):
            return False
        m = self._tags[self._cursor]
        tag_str = m.group(0)
        cur_cls = self.get_attribute("class")
        if cur_cls is not None:
            parts = cur_cls.split()
            if class_name not in parts:
                parts.append(class_name)
                new_tag = re.sub(
                    r'class\s*=\s*(?:"[^"]*"|\'[^\']*\')',
                    f'class="{" ".join(parts)}"',
                    tag_str,
                    count=1,
                    flags=re.IGNORECASE,
                )
                self.html = self.html[:m.start()] + new_tag + self.html[m.end():]
                self._tags = list(re.finditer(r"<([a-zA-Z0-9:-]+)([^>]*)>", self.html))
        else:
            new_tag = tag_str[:-1] + f' class="{class_name}">'
            self.html = self.html[:m.start()] + new_tag + self.html[m.end():]
            self._tags = list(re.finditer(r"<([a-zA-Z0-9:-]+)([^>]*)>", self.html))
        return True

    def get_updated_html(self) -> str:
        return self.html


WP_HTML_Tag_Processor = WS_HTML_Tag_Processor
WP_HTML_Processor = WS_HTML_Tag_Processor
