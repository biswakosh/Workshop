"""
Workshop Entity Actions Registry (`ws_includes/class_ws_entity_actions_registry.py`).
Python equivalent of `wp-includes/class-wp-entity-actions-registry.php`.
"""

from typing import Any


class WS_Entity_Actions_Registry:
    """Registry for entity-level UI and API actions."""

    _instance: "WS_Entity_Actions_Registry | None" = None

    def __init__(self) -> None:
        self.actions: dict[str, dict[str, dict[str, Any]]] = {}

    @classmethod
    def get_instance(cls) -> "WS_Entity_Actions_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, entity_type: str, action_name: str, args: dict[str, Any]) -> bool:
        self.actions.setdefault(entity_type, {})[action_name] = dict(args)
        return True

    def get_registered(self, entity_type: str) -> dict[str, dict[str, Any]]:
        return dict(self.actions.get(entity_type, {}))


WP_Entity_Actions_Registry = WS_Entity_Actions_Registry
