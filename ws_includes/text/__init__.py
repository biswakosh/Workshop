"""Workshop Text Processing Package (`ws_includes/text/__init__.py`)."""
from ws_includes.text.diff import Text_Diff, ws_text_diff
from ws_includes.text.exception import Text_Exception

__all__ = ["Text_Diff", "ws_text_diff", "Text_Exception"]
