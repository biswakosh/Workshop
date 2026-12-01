"""
Workshop AI & Connector Client (`ws_includes/ai_client/__init__.py`).
Python equivalent of `wp-includes/ai-client/`.
"""

from typing import Any
from ws_includes.connectors import get_registered_connectors


class WS_AI_Client:
    """Connector bridge for external model/webhook providers configured in Workshop Settings."""

    @staticmethod
    def get_providers() -> dict[str, Any]:
        return get_registered_connectors()

    @staticmethod
    def is_configured() -> bool:
        cfg = get_registered_connectors()
        return bool(cfg.get("webhook_url") or cfg.get("search_provider"))


AiClient = WS_AI_Client

__all__ = ["WS_AI_Client", "AiClient"]
