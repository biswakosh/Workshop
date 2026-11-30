"""
Workshop Comment Object Class (`ws_includes/class_ws_comment.py`).
Python equivalent of WordPress `wp-includes/class-wp-comment.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.db import wsdb


class WS_Comment:
    """Core class used to implement the Comment object."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        raw = data or {}
        self.comment_ID: int = int(raw.get("comment_ID", 0))
        self.comment_post_ID: int = int(raw.get("comment_post_ID", 0))
        self.comment_author: str = str(raw.get("comment_author", ""))
        self.comment_author_email: str = str(raw.get("comment_author_email", ""))
        self.comment_author_url: str = str(raw.get("comment_author_url", ""))
        self.comment_author_IP: str = str(raw.get("comment_author_IP", ""))
        self.comment_date: str = str(raw.get("comment_date", ""))
        self.comment_date_gmt: str = str(raw.get("comment_date_gmt", ""))
        self.comment_content: str = str(raw.get("comment_content", ""))
        self.comment_karma: int = int(raw.get("comment_karma", 0))
        self.comment_approved: str = str(raw.get("comment_approved", "1"))
        self.comment_agent: str = str(raw.get("comment_agent", ""))
        self.comment_type: str = str(raw.get("comment_type", "comment"))
        self.comment_parent: int = int(raw.get("comment_parent", 0))
        self.user_id: int = int(raw.get("user_id", 0))

    def to_dict(self) -> dict[str, Any]:
        return {
            "comment_ID": self.comment_ID,
            "comment_post_ID": self.comment_post_ID,
            "comment_author": self.comment_author,
            "comment_author_email": self.comment_author_email,
            "comment_author_url": self.comment_author_url,
            "comment_author_IP": self.comment_author_IP,
            "comment_date": self.comment_date,
            "comment_date_gmt": self.comment_date_gmt,
            "comment_content": self.comment_content,
            "comment_karma": self.comment_karma,
            "comment_approved": self.comment_approved,
            "comment_agent": self.comment_agent,
            "comment_type": self.comment_type,
            "comment_parent": self.comment_parent,
            "user_id": self.user_id,
        }

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item, None)

    def __setitem__(self, key: str, value: Any) -> None:
        setattr(self, key, value)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    @classmethod
    def get_instance(cls, comment_id: int) -> Optional["WS_Comment"]:
        p = ws_config.WS_TABLE_PREFIX
        row = wsdb.get_row(f"SELECT * FROM {p}comments WHERE comment_ID = ?", (comment_id,))
        return cls(row) if row else None


# WordPress compatibility alias
WP_Comment = WS_Comment
