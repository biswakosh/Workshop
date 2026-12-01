"""
Workshop Plugin Dependencies (`ws_includes/class_ws_plugin_dependencies.py`).
Python equivalent of `wp-includes/class-wp-plugin-dependencies.php`.
"""

from typing import Any


class WS_Plugin_Dependencies:
    """Resolves Requires Plugins headers across installed Workshop/WordPress plugins."""

    _dependencies: dict[str, list[str]] = {}

    @classmethod
    def initialize(cls, plugins: dict[str, dict[str, Any]] | None = None) -> None:
        cls._dependencies = {}
        for slug, meta in (plugins or {}).items():
            reqs = meta.get("RequiresPlugins", [])
            if isinstance(reqs, str):
                reqs = [r.strip() for r in reqs.split(",") if r.strip()]
            cls._dependencies[slug] = list(reqs)

    @classmethod
    def get_dependencies(cls, plugin_file: str) -> list[str]:
        return list(cls._dependencies.get(plugin_file, []))


WP_Plugin_Dependencies = WS_Plugin_Dependencies
