"""
Workshop Meta Boxes API (`ws_admin/includes/meta_boxes.py`).
Python equivalent of `wp-admin/includes/meta-boxes.php`.
"""

from typing import Any, Callable

_META_BOXES: list[dict[str, Any]] = []


def add_meta_box(box_id: str, title: str, callback: Callable[..., str], screen: str = "post", context: str = "advanced", priority: str = "default") -> None:
    _META_BOXES.append({
        "id": box_id,
        "title": title,
        "callback": callback,
        "screen": screen,
        "context": context,
        "priority": priority,
    })


def get_meta_boxes(screen: str = "post") -> list[dict[str, Any]]:
    return [b for b in _META_BOXES if b["screen"] in (screen, "all")]
