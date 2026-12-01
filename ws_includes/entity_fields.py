"""
Workshop Entity Fields API (`ws_includes/entity_fields.py`).
Python equivalent of `wp-includes/entity-fields.php`.
"""

from typing import Any
from ws_includes.class_ws_entity_fields_registry import WS_Entity_Fields_Registry


def register_entity_field(entity_type: str, field_name: str, args: dict[str, Any]) -> bool:
    return WS_Entity_Fields_Registry.get_instance().register(entity_type, field_name, args)


def get_entity_fields(entity_type: str) -> dict[str, dict[str, Any]]:
    return WS_Entity_Fields_Registry.get_instance().get_registered(entity_type)
