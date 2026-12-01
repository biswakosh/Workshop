"""POMO Translation Entry (`ws_includes/pomo/entry.py`)."""
from typing import Any


class Translation_Entry:
    def __init__(self, args: dict[str, Any] | None = None) -> None:
        raw = args or {}
        self.singular = str(raw.get("singular", ""))
        self.plural = str(raw.get("plural", ""))
        self.translations = list(raw.get("translations", []))
        self.context = raw.get("context")
        self.is_plural = bool(self.plural)
