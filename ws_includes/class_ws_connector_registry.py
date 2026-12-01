"""
Workshop Connector Registry (`ws_includes/class_ws_connector_registry.py`).
Python equivalent of `wp-includes/class-wp-connector-registry.php`.
"""

from typing import Any
from ws_includes.connectors import get_registered_connectors, update_connector_settings


class WS_Connector_Registry:
    """Registry for external service/AI/webhook connectors."""

    _instance: "WS_Connector_Registry | None" = None

    def __init__(self) -> None:
        self.connectors: dict[str, dict[str, Any]] = {}

    @classmethod
    def get_instance(cls) -> "WS_Connector_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, slug: str, args: dict[str, Any]) -> bool:
        self.connectors[slug] = dict(args)
        return True

    def get_all(self) -> dict[str, Any]:
        merged = dict(self.connectors)
        saved = get_registered_connectors()
        if saved:
            merged["saved_settings"] = saved
        return merged

    def save_settings(self, settings: dict[str, Any]) -> None:
        update_connector_settings(settings)


WP_Connector_Registry = WS_Connector_Registry
