"""
Workshop Script Modules Class (`ws_includes/class_ws_script_modules.py`).
Python equivalent of `wp-includes/class-wp-script-modules.php`.
"""

from typing import Any


class WS_Script_Modules:
    """Manages ES module scripts and import maps."""

    def __init__(self) -> None:
        self.registered: dict[str, dict[str, Any]] = {}
        self.enqueued: set[str] = set()

    def register(self, id: str, src: str, deps: list[Any] | None = None, version: str | bool = False) -> None:
        self.registered[id] = {"src": src, "deps": list(deps or []), "version": version}

    def enqueue(self, id: str, src: str = "", deps: list[Any] | None = None, version: str | bool = False) -> None:
        if src and id not in self.registered:
            self.register(id, src, deps, version)
        self.enqueued.add(id)

    def dequeue(self, id: str) -> None:
        self.enqueued.discard(id)

    def get_import_map(self) -> dict[str, dict[str, str]]:
        imports = {mid: str(meta["src"]) for mid, meta in self.registered.items() if mid in self.enqueued and meta.get("src")}
        return {"imports": imports}


WP_Script_Modules = WS_Script_Modules
