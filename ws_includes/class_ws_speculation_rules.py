"""
Workshop Speculation Rules (`ws_includes/class_ws_speculation_rules.py`).
Python equivalent of `wp-includes/class-wp-speculation-rules.php`.
"""

import json
from typing import Any


class WS_Speculation_Rules:
    """Generates Speculation Rules JSON for browser prefetch/prerender."""

    def __init__(self) -> None:
        self.rules: dict[str, list[dict[str, Any]]] = {"prefetch": [], "prerender": []}

    def add_rule(self, mode: str, id: str, rule: dict[str, Any]) -> bool:
        if mode not in ("prefetch", "prerender"):
            return False
        self.rules[mode].append({"id": id, **rule})
        return True

    def to_json(self) -> str:
        payload = {k: [{ik: iv for ik, iv in r.items() if ik != "id"} for r in v] for k, v in self.rules.items() if v}
        return json.dumps(payload)


WP_Speculation_Rules = WS_Speculation_Rules
