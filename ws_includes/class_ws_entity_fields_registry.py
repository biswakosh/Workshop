"""
Workshop Entity Fields Registry (`ws_includes/class_ws_entity_fields_registry.py`).
Python equivalent of `wp-includes/class-wp-entity-fields-registry.php`.
"""

from typing import Any


class WS_Entity_Fields_Registry:
    """Registry for DataViews/editor entity field definitions."""

    _instance: "WS_Entity_Fields_Registry | None" = None

    def __init__(self) -> None:
        self.fields: dict[str, dict[str, dict[str, Any]]] = {}

    @classmethod
    def get_instance(cls) -> "WS_Entity_Fields_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, entity_type: str, field_name: str, args: dict[str, Any]) -> bool:
        self.fields.setdefault(entity_type, {})[field_name] = dict(args)
        return True

    def get_registered(self, entity_type: str) -> dict[str, dict[str, Any]]:
        return dict(self.fields.get(entity_type, {}))


WP_Entity_Fields_Registry = WS_Entity_Fields_Registry
