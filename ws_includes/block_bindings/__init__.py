"""
Workshop Block Bindings Registry & Source Classes + Loader (`ws_includes/block_bindings/__init__.py`).
Python equivalent of `wp-includes/block-bindings.php` and `wp-includes/block-bindings/`.
"""

from typing import Any, Callable


class WS_Block_Bindings_Source:
    """Represents a registered block bindings data source."""

    def __init__(
        self,
        name: str,
        label: str = "",
        get_value_callback: Callable | None = None,
        uses_context: list[str] | None = None,
    ) -> None:
        self.name = name
        self.label = label or name
        self.get_value_callback = get_value_callback
        self.uses_context = uses_context or []

    def get_value(self, source_args: dict[str, Any], block_instance: Any, attribute_name: str) -> Any:
        if callable(self.get_value_callback):
            return self.get_value_callback(source_args, block_instance, attribute_name)
        return None


class WS_Block_Bindings_Registry:
    """Singleton registry for block binding sources."""

    _instance: "WS_Block_Bindings_Registry | None" = None

    def __init__(self) -> None:
        self.sources: dict[str, WS_Block_Bindings_Source] = {}

    @classmethod
    def get_instance(cls) -> "WS_Block_Bindings_Registry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def register(self, source_name: str, source_properties: dict[str, Any]) -> WS_Block_Bindings_Source:
        src = WS_Block_Bindings_Source(
            name=source_name,
            label=str(source_properties.get("label", source_name)),
            get_value_callback=source_properties.get("get_value_callback"),
            uses_context=list(source_properties.get("uses_context", [])),
        )
        self.sources[source_name] = src
        return src

    def unregister(self, source_name: str) -> bool:
        if source_name in self.sources:
            del self.sources[source_name]
            return True
        return False

    def get_registered(self, source_name: str) -> WS_Block_Bindings_Source | None:
        return self.sources.get(source_name)

    def get_all_registered(self) -> dict[str, WS_Block_Bindings_Source]:
        return dict(self.sources)


def register_block_bindings_source(source_name: str, source_properties: dict[str, Any]) -> WS_Block_Bindings_Source:
    return WS_Block_Bindings_Registry.get_instance().register(source_name, source_properties)


def unregister_block_bindings_source(source_name: str) -> bool:
    return WS_Block_Bindings_Registry.get_instance().unregister(source_name)


def get_block_bindings_source(source_name: str) -> WS_Block_Bindings_Source | None:
    return WS_Block_Bindings_Registry.get_instance().get_registered(source_name)


def get_all_registered_block_bindings_sources() -> dict[str, WS_Block_Bindings_Source]:
    return WS_Block_Bindings_Registry.get_instance().get_all_registered()


WP_Block_Bindings_Source = WS_Block_Bindings_Source
WP_Block_Bindings_Registry = WS_Block_Bindings_Registry

from ws_includes.block_bindings.pattern_overrides import register_block_bindings_pattern_overrides_source
from ws_includes.block_bindings.post_data import register_block_bindings_post_data_source
from ws_includes.block_bindings.post_meta import register_block_bindings_post_meta_source
from ws_includes.block_bindings.term_data import register_block_bindings_term_data_source


def register_core_block_bindings_sources() -> None:
    register_block_bindings_post_meta_source()
    register_block_bindings_post_data_source()
    register_block_bindings_term_data_source()
    register_block_bindings_pattern_overrides_source()


register_core_block_bindings_sources()

__all__ = [
    "WS_Block_Bindings_Source",
    "WP_Block_Bindings_Source",
    "WS_Block_Bindings_Registry",
    "WP_Block_Bindings_Registry",
    "register_block_bindings_source",
    "unregister_block_bindings_source",
    "get_block_bindings_source",
    "get_all_registered_block_bindings_sources",
    "register_core_block_bindings_sources",
]
