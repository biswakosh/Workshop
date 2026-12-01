"""REST Meta Fields Base (`ws_includes/rest_api/fields/class_ws_rest_meta_fields.py`)."""
from typing import Any
from ws_includes.meta import get_metadata, update_metadata


class WS_REST_Meta_Fields:
    def __init__(self, meta_type: str) -> None:
        self.meta_type = meta_type

    def get_value(self, object_id: int, request: Any = None) -> dict[str, Any]:
        return get_metadata(self.meta_type, object_id) or {}

    def update_value(self, meta: dict[str, Any], object_id: int) -> bool:
        for k, v in (meta or {}).items():
            update_metadata(self.meta_type, object_id, k, v)
        return True


WP_REST_Meta_Fields = WS_REST_Meta_Fields
