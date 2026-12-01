"""
Workshop Icons API (`ws_includes/icons.py`).
Python equivalent of `wp-includes/icons.php`.
"""

from typing import Any
from ws_includes.class_ws_icon_collections_registry import WS_Icon_Collections_Registry
from ws_includes.class_ws_icons_registry import WS_Icons_Registry


def register_icon(name: str, args: dict[str, Any]) -> bool:
    return WS_Icons_Registry.get_instance().register(name, args)


def register_icon_collection(slug: str, args: dict[str, Any]) -> bool:
    return WS_Icon_Collections_Registry.get_instance().register(slug, args)


def get_registered_icons() -> dict[str, dict[str, Any]]:
    return WS_Icons_Registry.get_instance().get_all_registered()
