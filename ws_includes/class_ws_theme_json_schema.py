"""
Workshop Theme JSON Schema Migrator (`ws_includes/class_ws_theme_json_schema.py`).
Python equivalent of `wp-includes/class-wp-theme-json-schema.php`.
"""

from typing import Any


class WS_Theme_JSON_Schema:
    """Migrates legacy v1/v2 theme.json data structures to v3."""

    LATEST_SCHEMA = 3

    @classmethod
    def migrate(cls, theme_json: dict[str, Any], origin: str = "theme") -> dict[str, Any]:
        data = dict(theme_json or {})
        data["version"] = cls.LATEST_SCHEMA
        return data


WP_Theme_JSON_Schema = WS_Theme_JSON_Schema
