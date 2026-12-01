"""
Workshop Entity Utilities (`ws_includes/entity_utils.py`).
Python equivalent of `wp-includes/entity-utils.php`.
"""

from typing import Any


def normalize_entity_type(kind: str, name: str) -> str:
    return f"{kind}/{name}".strip("/")


def get_entity_identifier(item: dict[str, Any]) -> Any:
    return item.get("ID") or item.get("id") or item.get("slug")
