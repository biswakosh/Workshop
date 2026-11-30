"""
Workshop Post Object Class (`ws_includes/class_ws_post.py`).
Python equivalent of WordPress `wp-includes/class-wp-post.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.db import wsdb


class WS_Post:
    """Core class used to implement the Post object."""

    def __init__(self, post: dict[str, Any] | None = None) -> None:
        raw = post or {}
        self.ID: int = int(raw.get("ID", 0))
        self.post_author: int = int(raw.get("post_author", 1))
        self.post_date: str = str(raw.get("post_date", ""))
        self.post_date_gmt: str = str(raw.get("post_date_gmt", ""))
        self.post_content: str = str(raw.get("post_content", ""))
        self.post_title: str = str(raw.get("post_title", ""))
        self.post_excerpt: str = str(raw.get("post_excerpt", ""))
        self.post_status: str = str(raw.get("post_status", "publish"))
        self.comment_status: str = str(raw.get("comment_status", "open"))
        self.ping_status: str = str(raw.get("ping_status", "open"))
        self.post_password: str = str(raw.get("post_password", ""))
        self.post_name: str = str(raw.get("post_name", ""))
        self.to_ping: str = str(raw.get("to_ping", ""))
        self.pinged: str = str(raw.get("pinged", ""))
        self.post_modified: str = str(raw.get("post_modified", ""))
        self.post_modified_gmt: str = str(raw.get("post_modified_gmt", ""))
        self.post_content_filtered: str = str(raw.get("post_content_filtered", ""))
        self.post_parent: int = int(raw.get("post_parent", 0))
        self.guid: str = str(raw.get("guid", ""))
        self.menu_order: int = int(raw.get("menu_order", 0))
        self.post_type: str = str(raw.get("post_type", "post"))
        self.post_mime_type: str = str(raw.get("post_mime_type", ""))
        self.comment_count: int = int(raw.get("comment_count", 0))
        self.filter: str = "raw"

    def to_dict(self) -> dict[str, Any]:
        return {
            "ID": self.ID,
            "post_author": self.post_author,
            "post_date": self.post_date,
            "post_date_gmt": self.post_date_gmt,
            "post_content": self.post_content,
            "post_title": self.post_title,
            "post_excerpt": self.post_excerpt,
            "post_status": self.post_status,
            "comment_status": self.comment_status,
            "ping_status": self.ping_status,
            "post_password": self.post_password,
            "post_name": self.post_name,
            "to_ping": self.to_ping,
            "pinged": self.pinged,
            "post_modified": self.post_modified,
            "post_modified_gmt": self.post_modified_gmt,
            "post_content_filtered": self.post_content_filtered,
            "post_parent": self.post_parent,
            "guid": self.guid,
            "menu_order": self.menu_order,
            "post_type": self.post_type,
            "post_mime_type": self.post_mime_type,
            "comment_count": self.comment_count,
        }

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item, None)

    def __setitem__(self, key: str, value: Any) -> None:
        setattr(self, key, value)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    @classmethod
    def get_instance(cls, post_id: int) -> Optional["WS_Post"]:
        p = ws_config.WS_TABLE_PREFIX
        row = wsdb.get_row(f"SELECT * FROM {p}posts WHERE ID = ?", (post_id,))
        return cls(row) if row else None


# WordPress compatibility alias
WP_Post = WS_Post
