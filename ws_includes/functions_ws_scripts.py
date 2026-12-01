"""
Workshop Script Dependencies Procedural API (`ws_includes/functions_ws_scripts.py`).
Python equivalent of `wp-includes/functions.wp-scripts.php`.
"""

from ws_includes.class_ws_scripts import WS_Scripts
from ws_includes.hooks import ws_enqueue_script

_ws_scripts = WS_Scripts()


def wp_scripts() -> WS_Scripts:
    return _ws_scripts


def wp_register_script(handle: str, src: str, deps: list[str] | None = None, ver: str | bool = False, in_footer: bool = False) -> bool:
    return _ws_scripts.add(handle, src, deps, ver, in_footer)


def wp_enqueue_script(handle: str, src: str = "", deps: list[str] | None = None, ver: str | bool = False, in_footer: bool = False) -> None:
    ws_enqueue_script(handle, src, deps, ver, in_footer)
    _ws_scripts.enqueue(handle)


def wp_dequeue_script(handle: str) -> None:
    _ws_scripts.dequeue(handle)


def wp_script_is(handle: str, status: str = "enqueued") -> bool:
    return bool(_ws_scripts.query(handle, "queue" if status == "enqueued" else status))
