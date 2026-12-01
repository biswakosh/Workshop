"""
Workshop Table Text Diff Renderer (`ws_includes/class_ws_text_diff_renderer_table.py`).
Python equivalent of `wp-includes/class-wp-text-diff-renderer-table.php`.
"""

import difflib


class WS_Text_Diff_Renderer_Table:
    """Renders side-by-side HTML diff tables."""

    def render(self, old_text: str, new_text: str) -> str:
        differ = difflib.HtmlDiff()
        return differ.make_table(old_text.splitlines(), new_text.splitlines(), "Old", "New")


WP_Text_Diff_Renderer_Table = WS_Text_Diff_Renderer_Table
