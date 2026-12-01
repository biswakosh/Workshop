"""
Workshop Style Dependencies Procedural API (`ws_includes/functions_ws_styles.py`).
Python equivalent of `wp-includes/functions.wp-styles.php`.
"""

from ws_includes.class_ws_styles import WS_Styles
from ws_includes.hooks import ws_enqueue_style

_ws_styles = WS_Styles()


def wp_styles() -> WS_Styles:
    return _ws_styles


def wp_register_style(handle: str, src: str, deps: list[str] | None = None, ver: str | bool = False, media: str = "all") -> bool:
    return _ws_styles.add(handle, src, deps, ver, media)


def wp_enqueue_style(handle: str, src: str = "", deps: list[str] | None = None, ver: str | bool = False, media: str = "all") -> None:
    ws_enqueue_style(handle, src, deps, ver, media)
    _ws_styles.enqueue(handle)


def wp_dequeue_style(handle: str) -> None:
    _ws_styles.dequeue(handle)


def wp_style_is(handle: str, status: str = "enqueued") -> bool:
    return bool(_ws_styles.query(handle, "queue" if status == "enqueued" else status))
