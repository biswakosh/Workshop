"""
Workshop JSON Compatibility (`ws_includes/class_json.py`).
Python equivalent of `wp-includes/class-json.php`.
"""

import json
from typing import Any


class Services_JSON:
    """Deprecated JSON helper wrapping Python's json module."""

    def encode(self, var: Any) -> str:
        return json.dumps(var)

    def decode(self, str_val: str) -> Any:
        return json.loads(str_val)
