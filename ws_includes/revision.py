"""
Workshop Revision, Bookmark, Author & Admin Bar Helpers.
"""

from typing import Any
import ws_config
from ws_includes.db import get_post_revisions, wsdb


def wp_get_post_revisions(post_id: int = 0) -> list[dict[str, Any]]:
    return get_post_revisions(post_id)


def get_bookmarks(args: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(f"SELECT * FROM {p}links ORDER BY link_id DESC")
