"""
Workshop Block Templates Registry (`ws_includes/class_ws_block_templates_registry.py`).
Python equivalent of `wp-includes/class-wp-block-templates-registry.php`.
"""

from typing import Any
from ws_includes.class_ws_block_template import WS_Block_Template


class WS_Block_Templates_Registry:
    """Registry for programmatically registered block templates."""

    _instance: "WS_Block_Templates_Registry | None" = None

    def __init__(self) -> None:
        self.registered_templates: dict[str, WS_Block_Template] = {}

    @classmethod
    def get_instance(cls) -> "WS_Block_Templates_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, template_name: str, args: dict[str, Any]) -> WS_Block_Template:
        tpl = WS_Block_Template({"id": template_name, "slug": template_name.split("//")[-1], **args})
        self.registered_templates[template_name] = tpl
        return tpl

    def unregister(self, template_name: str) -> bool:
        return bool(self.registered_templates.pop(template_name, None))

    def get_all_registered(self) -> dict[str, WS_Block_Template]:
        return dict(self.registered_templates)


WP_Block_Templates_Registry = WS_Block_Templates_Registry
