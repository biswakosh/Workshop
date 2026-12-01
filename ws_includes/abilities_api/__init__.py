"""
Workshop Abilities API Package (`ws_includes/abilities_api/__init__.py`).
Python equivalent of `wp-includes/abilities-api/`.
"""

from typing import Any
from ws_includes.abilities_api.class_ws_ability import WP_Ability, WS_Ability

_abilities_registry: dict[str, WS_Ability] = {}
_ability_categories: dict[str, dict[str, Any]] = {"core": {"label": "Core"}}


def ws_register_ability(name: str, args: dict[str, Any]) -> WS_Ability:
    ability = WS_Ability(
        name=name,
        label=str(args.get("label", name)),
        description=str(args.get("description", "")),
        category=str(args.get("category", "core")),
        execute_callback=args.get("execute_callback"),
        permission_callback=args.get("permission_callback"),
        input_schema=args.get("input_schema"),
    )
    _abilities_registry[name] = ability
    return ability


def ws_get_ability(name: str) -> WS_Ability | None:
    return _abilities_registry.get(name)


def ws_get_abilities() -> dict[str, WS_Ability]:
    return dict(_abilities_registry)


wp_register_ability = ws_register_ability
wp_get_ability = ws_get_ability
wp_get_abilities = ws_get_abilities

__all__ = [
    "WS_Ability",
    "WP_Ability",
    "ws_register_ability",
    "ws_get_ability",
    "ws_get_abilities",
    "wp_register_ability",
    "wp_get_ability",
    "wp_get_abilities",
]
