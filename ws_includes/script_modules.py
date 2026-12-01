"""
Workshop Script Modules API (`ws_includes/script_modules.py`).
Python equivalent of `wp-includes/script-modules.php`.
"""

from typing import Any
from ws_includes.class_ws_script_modules import WS_Script_Modules

_script_modules = WS_Script_Modules()


def ws_script_modules() -> WS_Script_Modules:
    return _script_modules


def ws_register_script_module(id: str, src: str, deps: list[Any] | None = None, version: str | bool = False) -> None:
    _script_modules.register(id, src, deps, version)


def ws_enqueue_script_module(id: str, src: str = "", deps: list[Any] | None = None, version: str | bool = False) -> None:
    _script_modules.enqueue(id, src, deps, version)


def ws_dequeue_script_module(id: str) -> None:
    _script_modules.dequeue(id)


wp_script_modules = ws_script_modules
wp_register_script_module = ws_register_script_module
wp_enqueue_script_module = ws_enqueue_script_module
wp_dequeue_script_module = ws_dequeue_script_module
