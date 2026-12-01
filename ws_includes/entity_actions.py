"""
Workshop Entity Actions API (`ws_includes/entity_actions.py`).
Python equivalent of `wp-includes/entity-actions.php`.
"""

from typing import Any
from ws_includes.class_ws_entity_actions_registry import WS_Entity_Actions_Registry


def register_entity_action(entity_type: str, action_name: str, args: dict[str, Any]) -> bool:
    return WS_Entity_Actions_Registry.get_instance().register(entity_type, action_name, args)


def get_entity_actions(entity_type: str) -> dict[str, dict[str, Any]]:
    return WS_Entity_Actions_Registry.get_instance().get_registered(entity_type)
