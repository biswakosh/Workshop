"""
Workshop Text Diff Engine (`ws_includes/text/diff.py`).
Python equivalent of `wp-includes/Text/Diff.php`.
"""

import difflib


class Text_Diff:
    """Computes line-by-line unified and HTML diffs for post revisions."""

    def __init__(self, from_lines: list[str], to_lines: list[str]) -> None:
        self.from_lines = from_lines
        self.to_lines = to_lines

    def get_unified_diff(self, from_label: str = "Old", to_label: str = "New") -> str:
        return "\n".join(
            difflib.unified_diff(self.from_lines, self.to_lines, fromfile=from_label, tofile=to_label, lineterm="")
        )

    def get_html_table_diff(self) -> str:
        return difflib.HtmlDiff().make_table(self.from_lines, self.to_lines, context=True)


def ws_text_diff(left_string: str, right_string: str) -> str:
    """Generate an HTML table diff between two revisions."""
    diff = Text_Diff(left_string.splitlines(), right_string.splitlines())
    return diff.get_html_table_diff()
