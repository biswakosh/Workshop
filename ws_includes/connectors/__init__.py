"""
Workshop Connectors Registry (`ws_includes/connectors/__init__.py`).
Python equivalent of `wp-includes/connectors.php` and `wp-includes/ai-client/`.
"""

from typing import Any
from ws_includes.db import get_option, update_option


def get_registered_connectors() -> dict[str, Any]:
    cfg = get_option("ws_connectors", {})
    return cfg if isinstance(cfg, dict) else {}


def update_connector_settings(settings: dict[str, Any]) -> None:
    update_option("ws_connectors", settings)
