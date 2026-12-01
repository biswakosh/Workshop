"""
Workshop Abilities API (`ws_includes/abilities_api/class_ws_ability.py`).
Python equivalent of `wp-includes/abilities-api/class-wp-ability.php`.
"""

from typing import Any, Callable


class WS_Ability:
    """Represents a registered Workshop capability/action unit."""

    def __init__(
        self,
        name: str,
        label: str = "",
        description: str = "",
        category: str = "core",
        execute_callback: Callable[..., Any] | None = None,
        permission_callback: Callable[..., bool] | None = None,
        input_schema: dict[str, Any] | None = None,
    ) -> None:
        self.name = name
        self.label = label or name
        self.description = description
        self.category = category
        self.execute_callback = execute_callback
        self.permission_callback = permission_callback
        self.input_schema = input_schema or {}

    def execute(self, args: dict[str, Any] | None = None) -> Any:
        if self.permission_callback and not self.permission_callback(args or {}):
            raise PermissionError(f"Permission denied for ability '{self.name}'")
        if self.execute_callback:
            return self.execute_callback(args or {})
        return None


WP_Ability = WS_Ability
