"""
Workshop JSON Schema Validator & Registry (`ws_includes/json_schema.py`).
Python equivalent of `wp-includes/json-schema.php`.
"""

from typing import Any


def rest_validate_value_from_schema(value: Any, schema: dict[str, Any], param: str = "") -> bool:
    expected = schema.get("type")
    if not expected:
        return True
    type_map = {
        "string": str,
        "integer": int,
        "number": (int, float),
        "boolean": bool,
        "array": list,
        "object": dict,
    }
    py_type = type_map.get(expected)
    if py_type and not isinstance(value, py_type):
        return False
    return True


def rest_sanitize_value_from_schema(value: Any, schema: dict[str, Any], param: str = "") -> Any:
    expected = schema.get("type")
    if expected == "string":
        return str(value)
    if expected == "integer":
        return int(value)
    if expected == "boolean":
        return bool(value)
    return value
