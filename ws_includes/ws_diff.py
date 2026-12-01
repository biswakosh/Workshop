"""
Workshop Diff Engine Loader (`ws_includes/ws_diff.py`).
Python equivalent of `wp-includes/wp-diff.php`.
"""

from ws_includes.class_ws_text_diff_renderer_inline import WP_Text_Diff_Renderer_inline, WS_Text_Diff_Renderer_inline
from ws_includes.class_ws_text_diff_renderer_table import WP_Text_Diff_Renderer_Table, WS_Text_Diff_Renderer_Table
from ws_includes.text.diff import Text_Diff, ws_text_diff

__all__ = [
    "Text_Diff",
    "ws_text_diff",
    "WS_Text_Diff_Renderer_inline",
    "WP_Text_Diff_Renderer_inline",
    "WS_Text_Diff_Renderer_Table",
    "WP_Text_Diff_Renderer_Table",
]
