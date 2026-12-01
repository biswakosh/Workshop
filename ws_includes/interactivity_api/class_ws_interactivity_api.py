"""
Workshop Interactivity API (`ws_includes/interactivity_api/class_ws_interactivity_api.py`).
Python equivalent of `wp-includes/interactivity-api/class-wp-interactivity-api.php`.
"""

import json
from typing import Any


class WS_Interactivity_API:
    """Manages interactive directive state stores for block themes."""

    def __init__(self) -> None:
        self._state: dict[str, dict[str, Any]] = {}

    def state(self, store_namespace: str, state: dict[str, Any] | None = None) -> dict[str, Any]:
        if store_namespace not in self._state:
            self._state[store_namespace] = {}
        if state:
            self._state[store_namespace].update(state)
        return self._state[store_namespace]

    def get_serialized_state(self) -> str:
        if not self._state:
            return ""
        return f'<script type="application/json" id="ws-interactivity-state">{json.dumps(self._state)}</script>'


_interactivity = WS_Interactivity_API()


def ws_interactivity() -> WS_Interactivity_API:
    return _interactivity


wp_interactivity = ws_interactivity
WP_Interactivity_API = WS_Interactivity_API
