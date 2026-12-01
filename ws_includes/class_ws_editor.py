"""
Workshop Rich Text Editor API (`ws_includes/class_ws_editor.py`).
Python equivalent of `wp-includes/class-wp-editor.php`.
"""

from typing import Any
from ws_includes.formatting import esc_attr, esc_html


class WS_Editors:
    """Renders classic/WYSIWYG editor textareas for posts and plugins."""

    @staticmethod
    def editor(content: str, editor_id: str, settings: dict[str, Any] | None = None) -> str:
        opts = settings or {}
        name = str(opts.get("textarea_name", editor_id))
        rows = int(opts.get("textarea_rows", 10))
        return (
            f'<div id="ws-{esc_attr(editor_id)}-wrap" class="ws-core-ui ws-editor-wrap">'
            f'<textarea class="ws-editor-area" rows="{rows}" name="{esc_attr(name)}" id="{esc_attr(editor_id)}">'
            f"{esc_html(content)}</textarea></div>"
        )


_WP_Editors = WS_Editors
