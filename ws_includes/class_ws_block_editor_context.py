"""
Workshop Block Editor Context (`ws_includes/class_ws_block_editor_context.py`).
Python equivalent of `wp-includes/class-wp-block-editor-context.php`.
"""

from typing import Any


class WS_Block_Editor_Context:
    """Contains information about the current block editor context."""

    def __init__(self, settings: dict[str, Any] | None = None) -> None:
        settings = settings or {}
        self.name: str = str(settings.get("name", "core/edit-post"))
        self.post: Any = settings.get("post")


WP_Block_Editor_Context = WS_Block_Editor_Context
