"""
Workshop Inline Text Diff Renderer (`ws_includes/class_ws_text_diff_renderer_inline.py`).
Python equivalent of `wp-includes/class-wp-text-diff-renderer-inline.php`.
"""

import difflib


class WS_Text_Diff_Renderer_inline:
    """Renders word/line-level inline diff markers."""

    def render(self, old_text: str, new_text: str) -> str:
        sm = difflib.SequenceMatcher(None, old_text.splitlines(), new_text.splitlines())
        out: list[str] = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                out.extend(old_text.splitlines()[i1:i2])
            elif tag in ("replace", "delete"):
                out.extend(f"<del>{line}</del>" for line in old_text.splitlines()[i1:i2])
            if tag in ("replace", "insert"):
                out.extend(f"<ins>{line}</ins>" for line in new_text.splitlines()[j1:j2])
        return "\n".join(out)


WP_Text_Diff_Renderer_inline = WS_Text_Diff_Renderer_inline
