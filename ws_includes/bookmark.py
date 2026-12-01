"""
Workshop Bookmarks / Links API (`ws_includes/bookmark.py`).
Python equivalent of `wp-includes/bookmark.php`.
"""

from typing import Any
import ws_config
from ws_includes.db import wsdb


def get_bookmark(bookmark_id: int) -> dict[str, Any] | None:
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.get_row(f"SELECT * FROM {p}links WHERE link_id = ?", (int(bookmark_id),))


def get_bookmarks(args: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(f"SELECT * FROM {p}links ORDER BY link_name ASC")
