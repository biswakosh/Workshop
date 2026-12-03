"""
Workshop Post Core Functions (`ws_includes/post.py`).
Python equivalent of WordPress `wp-includes/post.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.class_ws_error import WS_Error
from ws_includes.class_ws_post import WS_Post
from ws_includes.db import save_post_revision, wsdb
from ws_includes.formatting import now_iso, slugify
from ws_includes.hooks import do_action
from ws_includes.query import WS_Query, get_post_by_id

_registered_post_types: dict[str, dict[str, Any]] = {
    "post": {"label": "Posts", "public": True, "hierarchical": False, "supports": ["title", "editor", "author", "thumbnail", "excerpt", "comments", "revisions"]},
    "page": {"label": "Pages", "public": True, "hierarchical": True, "supports": ["title", "editor", "author", "thumbnail", "page-attributes", "revisions"]},
    "attachment": {"label": "Media", "public": True, "hierarchical": False, "supports": ["title", "author", "comments"]},
    "revision": {"label": "Revisions", "public": False, "hierarchical": False, "supports": ["title", "editor", "author"]},
}


def register_post_type(post_type: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Register a custom post type."""
    data = {"label": post_type.title(), "public": True, "hierarchical": False, "supports": ["title", "editor"]}
    if args:
        data.update(args)
    _registered_post_types[post_type] = data
    return data


def post_type_exists(post_type: str) -> bool:
    """Check if a post type is registered."""
    return post_type in _registered_post_types


def get_post_types(args: dict[str, Any] | None = None, output: str = "names") -> list[Any] | dict[str, Any]:
    """Retrieve a list of registered post type names or objects."""
    if output == "objects":
        return dict(_registered_post_types)
    return list(_registered_post_types.keys())


def get_post(post: int | dict[str, Any] | WS_Post | None = None, output: str = "OBJECT") -> Optional[Any]:
    """Retrieve post data given a post ID or post object."""
    if post is None:
        return None
    if isinstance(post, WS_Post):
        p_obj = post
    elif isinstance(post, dict):
        p_obj = WS_Post(post)
    elif str(post).isdigit():
        p_obj = WS_Post.get_instance(int(post))
    else:
        return None

    if not p_obj:
        return None
    if output == "ARRAY_A":
        return p_obj.to_dict()
    return p_obj


def get_posts(args: dict[str, Any] | None = None) -> list[WS_Post]:
    """Retrieve list of latest posts or posts matching criteria."""
    params = dict(args or {})
    q = WS_Query(
        post_type=params.get("post_type", "post"),
        post_status=params.get("post_status", "publish"),
        posts_per_page=int(params.get("numberposts", params.get("posts_per_page", 5))),
        category_name=params.get("category_name", ""),
        order_by=params.get("orderby", "date"),
        order=params.get("order", "DESC"),
    )
    return [WS_Post(p) for p in q.posts]


def wp_insert_post(postarr: dict[str, Any], wp_error: bool = False) -> int | WS_Error:
    """Insert or update a post."""
    p = ws_config.WS_TABLE_PREFIX
    title = str(postarr.get("post_title", "")).strip()
    content = str(postarr.get("post_content", ""))
    excerpt = str(postarr.get("post_excerpt", ""))
    status = str(postarr.get("post_status", "publish"))
    post_type = str(postarr.get("post_type", "post"))
    author = int(postarr.get("post_author", 1))
    comment_status = str(postarr.get("comment_status", "open"))
    now = now_iso()
    slug = slugify(str(postarr.get("post_name", "") or title or "post"))

    edit_id = int(postarr["ID"]) if postarr.get("ID") and str(postarr["ID"]).isdigit() else None
    if edit_id:
        save_post_revision(edit_id, author, now)
        wsdb.execute(
            f"""
            UPDATE {p}posts SET
                post_title = ?, post_content = ?, post_excerpt = ?, post_status = ?,
                post_name = ?, comment_status = ?, post_modified = ?, post_modified_gmt = ?,
                post_author = ?, post_type = ?
            WHERE ID = ?
            """,
            (title, content, excerpt, status, slug, comment_status, now, now, author, post_type, edit_id),
        )
        do_action("save_post", edit_id, postarr, True)
        return edit_id
    else:
        base_slug = slug
        idx = 2
        while wsdb.get_row(f"SELECT ID FROM {p}posts WHERE post_name = ?", (slug,)):
            slug = f"{base_slug}-{idx}"
            idx += 1
        new_id = wsdb.execute(
            f"""
            INSERT INTO {p}posts (
                post_author, post_date, post_date_gmt, post_content, post_title,
                post_excerpt, post_status, comment_status, post_name,
                post_modified, post_modified_gmt, post_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (author, now, now, content, title, excerpt, status, comment_status, slug, now, now, post_type),
        )
        do_action("save_post", new_id, postarr, False)
        try:
            from ws_includes.fast_cache import clear_public_page_cache
            clear_public_page_cache()
        except Exception:
            pass
        return new_id


def wp_update_post(postarr: dict[str, Any], wp_error: bool = False) -> int | WS_Error:
    """Update a post with new post data."""
    if not postarr.get("ID"):
        if wp_error:
            return WS_Error("empty_id", "Cannot update post without an ID.")
        return 0
    return wp_insert_post(postarr, wp_error=wp_error)


def wp_delete_post(postid: int, force_delete: bool = False) -> Optional[WS_Post]:
    """Trash or permanently delete a post."""
    post = get_post(postid)
    if not post:
        return None
    p = ws_config.WS_TABLE_PREFIX
    if not force_delete and post.post_status != "trash":
        wsdb.execute(f"UPDATE {p}posts SET post_status = 'trash' WHERE ID = ?", (postid,))
        post.post_status = "trash"
        do_action("wp_trash_post", postid)
    else:
        wsdb.execute(f"DELETE FROM {p}posts WHERE ID = ?", (postid,))
        wsdb.execute(f"DELETE FROM {p}postmeta WHERE post_id = ?", (postid,))
        do_action("deleted_post", postid)
    try:
        from ws_includes.fast_cache import clear_public_page_cache
        clear_public_page_cache()
    except Exception:
        pass
    return post


def get_post_status(post: int | WS_Post | dict[str, Any] | None = None) -> str:
    """Retrieve the post status based on the post ID or object."""
    p = get_post(post)
    return p.post_status if p else ""


def get_post_type(post: int | WS_Post | dict[str, Any] | None = None) -> str:
    """Retrieve the post type based on the post ID or object."""
    p = get_post(post)
    return p.post_type if p else ""


def get_post_field(field: str, post: int | WS_Post | dict[str, Any] | None = None) -> Any:
    """Retrieve data from a post field based on Post ID or object."""
    p = get_post(post)
    return getattr(p, field, None) if p else None


ws_insert_post = wp_insert_post
ws_update_post = wp_update_post
ws_delete_post = wp_delete_post

