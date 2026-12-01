"""
Workshop Comment Walker (`ws_includes/class_walker_comment.py`).
Python equivalent of `wp-includes/class-walker-comment.php`.
"""

from typing import Any
from ws_includes.class_ws_walker import WS_Walker
from ws_includes.formatting import esc_html


class Walker_Comment(WS_Walker):
    tree_type = "comment"
    db_fields = {"parent": "comment_parent", "id": "comment_ID"}

    def start_el(self, output: list[str], item: Any, depth: int = 0, args: dict[str, Any] | None = None) -> None:
        author = esc_html(str(item.get("comment_author", "Anonymous") if isinstance(item, dict) else "Anonymous"))
        content = esc_html(str(item.get("comment_content", "") if isinstance(item, dict) else item))
        output.append(f'<li class="comment"><article><strong>{author}</strong><div>{content}</div></article>')
