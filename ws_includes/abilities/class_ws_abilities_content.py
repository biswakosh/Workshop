"""
Workshop Core Content Abilities (`ws_includes/abilities/class_ws_abilities_content.py`).
Python equivalent of `wp-includes/abilities/class-wp-abilities-content.php`.
"""

from typing import Any
from ws_includes.abilities_api import ws_register_ability
from ws_includes.db import wsdb
from ws_includes.post import ws_insert_post, ws_delete_post
from ws_includes.query import get_post_by_id, WS_Query


class WS_Abilities_Content:
    """Registers core content abilities (get/list/create/delete posts & pages)."""

    @staticmethod
    def register() -> None:
        ws_register_ability(
            "core/get-posts",
            {
                "label": "Get Posts",
                "description": "Retrieve published posts from Workshop.",
                "category": "content",
                "execute_callback": WS_Abilities_Content.get_posts,
            },
        )
        ws_register_ability(
            "core/get-post",
            {
                "label": "Get Post",
                "description": "Retrieve a single post by ID.",
                "category": "content",
                "execute_callback": WS_Abilities_Content.get_post,
            },
        )
        ws_register_ability(
            "core/create-post",
            {
                "label": "Create Post",
                "description": "Create a new post or page in Workshop.",
                "category": "content",
                "execute_callback": WS_Abilities_Content.create_post,
            },
        )
        ws_register_ability(
            "core/delete-post",
            {
                "label": "Delete Post",
                "description": "Move a post to trash or permanently delete it.",
                "category": "content",
                "execute_callback": WS_Abilities_Content.delete_post,
            },
        )

    @staticmethod
    def get_posts(args: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        args = args or {}
        q = WS_Query(
            post_type=str(args.get("post_type", "post")),
            post_status=str(args.get("post_status", "publish")),
            posts_per_page=int(args.get("per_page", 10)),
            paged=int(args.get("paged", 1)),
            search=str(args.get("search", "")),
        )
        return q.posts

    @staticmethod
    def get_post(args: dict[str, Any] | None = None) -> dict[str, Any] | None:
        post_id = int((args or {}).get("id", 0))
        return get_post_by_id(post_id) if post_id > 0 else None

    @staticmethod
    def create_post(args: dict[str, Any] | None = None) -> int:
        return ws_insert_post(args or {})

    @staticmethod
    def delete_post(args: dict[str, Any] | None = None) -> bool:
        data = args or {}
        post_id = int(data.get("id", 0))
        force = bool(data.get("force", False))
        return bool(ws_delete_post(post_id, force_delete=force))


WP_Abilities_Content = WS_Abilities_Content
