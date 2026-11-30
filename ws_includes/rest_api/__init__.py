"""
Workshop REST API (`ws_includes/rest_api/__init__.py`).
Exposes `/ws-json/ws/v2/*` (and `/wp-json/wp/v2/*` compatibility endpoints).
"""

from typing import Any

import ws_config
from ws_compat.plugin_engine import list_plugins
from ws_compat.theme_engine import list_themes
from ws_includes.auth import current_user_can
from ws_includes.db import get_option, get_post_revisions, save_post_revision, update_option, wsdb
from ws_includes.formatting import now_iso, slugify
from ws_includes.hooks import registry
from ws_includes.query import WS_Query, get_post_by_id, get_terms


def handle_rest_request(
    method: str,
    path: str,
    query_params: dict[str, str],
    body_data: dict[str, Any] | None,
    current_user: dict[str, Any] | None,
) -> tuple[int, dict[str, Any]]:
    normalized = path
    for prefix in ("/ws-json/ws/v2", "/wp-json/wp/v2", "/ws-json", "/wp-json"):
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):] or "/"
            break

    if normalized == "/":
        return 200, {
            "name": get_option("blogname", "Workshop"),
            "description": get_option("blogdescription", ""),
            "url": get_option("siteurl", "http://localhost:3000"),
            "generator": f"Workshop CMS {ws_config.WS_VERSION}",
            "namespaces": ["ws/v2", "wp/v2"],
            "routes": [
                "/ws-json/ws/v2/posts",
                "/ws-json/ws/v2/posts/<id>/revisions",
                "/ws-json/ws/v2/pages",
                "/ws-json/ws/v2/categories",
                "/ws-json/ws/v2/tags",
                "/ws-json/ws/v2/comments",
                "/ws-json/ws/v2/media",
                "/ws-json/ws/v2/types",
                "/ws-json/ws/v2/taxonomies",
                "/ws-json/ws/v2/search",
                "/ws-json/ws/v2/users",
                "/ws-json/ws/v2/themes",
                "/ws-json/ws/v2/plugins",
                "/ws-json/ws/v2/settings",
            ],
        }

    parts = [seg for seg in normalized.strip("/").split("/") if seg]
    resource = parts[0] if parts else ""
    item_id = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
    sub_resource = parts[2] if len(parts) > 2 else ""

    if resource in ("posts", "pages"):
        post_type = "page" if resource == "pages" else "post"
        if method == "GET":
            if item_id and sub_resource == "revisions":
                return 200, {"items": get_post_revisions(item_id)}
            if item_id:
                post = get_post_by_id(item_id)
                if not post or post["post_type"] != post_type:
                    return 404, {"code": "rest_post_invalid_id", "message": "Invalid post ID."}
                return 200, _serialize_post(post)
            per_page = int(query_params.get("per_page", "10"))
            page = int(query_params.get("page", "1"))
            search = query_params.get("search", "")
            q = WS_Query(post_type=post_type, posts_per_page=per_page, paged=page, search=search)
            return 200, {"items": [_serialize_post(p) for p in q.posts], "total": q.found_posts, "pages": q.max_num_pages}
        if method == "POST":
            if not current_user_can(current_user, "edit_posts"):
                return 401, {"code": "rest_forbidden", "message": "Authentication required."}
            data = body_data or {}
            title = str(data.get("title", "Untitled")).strip() or "Untitled"
            content = str(data.get("content", ""))
            status = str(data.get("status", "publish"))
            slug = slugify(str(data.get("slug", "") or title))
            now = now_iso()
            p = ws_config.WS_TABLE_PREFIX
            if item_id:
                save_post_revision(item_id, current_user["ID"], now)
                wsdb.execute(
                    f"UPDATE {p}posts SET post_title = ?, post_content = ?, post_status = ?, post_name = ?, post_modified = ?, post_modified_gmt = ? WHERE ID = ?",
                    (title, content, status, slug, now, now, item_id),
                )
                return 200, _serialize_post(get_post_by_id(item_id))
            new_id = wsdb.execute(
                f"""
                INSERT INTO {p}posts (
                    post_author, post_date, post_date_gmt, post_content, post_title,
                    post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (current_user["ID"], now, now, content, title, str(data.get("excerpt", "")), status, slug, now, now, post_type),
            )
            return 201, _serialize_post(get_post_by_id(new_id))
        if method == "DELETE" and item_id:
            if not current_user_can(current_user, "delete_posts"):
                return 401, {"code": "rest_forbidden", "message": "Authentication required."}
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(f"UPDATE {p}posts SET post_status = 'trash' WHERE ID = ?", (item_id,))
            return 200, {"deleted": True, "id": item_id}

    if resource == "search":
        search = query_params.get("search", "").strip()
        q_posts = WS_Query(post_type="post", posts_per_page=15, search=search).posts
        q_pages = WS_Query(post_type="page", posts_per_page=15, search=search).posts
        results = [
            {"id": it["ID"], "title": it["post_title"], "url": it["permalink"], "type": it["post_type"]}
            for it in (q_posts + q_pages)
        ]
        return 200, {"items": results}

    if resource == "types":
        return 200, registry.post_types

    if resource == "taxonomies":
        return 200, registry.taxonomies

    if resource == "categories":
        return 200, {"items": get_terms("category")}

    if resource == "tags":
        return 200, {"items": get_terms("post_tag")}

    if resource == "media":
        p = ws_config.WS_TABLE_PREFIX
        rows = wsdb.query(f"SELECT ID, post_title, post_name, guid, post_mime_type, post_date FROM {p}posts WHERE post_type = 'attachment' ORDER BY ID DESC")
        return 200, {"items": rows}

    if resource == "comments":
        p = ws_config.WS_TABLE_PREFIX
        rows = wsdb.query(f"SELECT * FROM {p}comments WHERE comment_approved = '1' ORDER BY comment_date DESC LIMIT 50")
        return 200, {"items": rows}

    if resource == "themes":
        return 200, {"active": get_option("stylesheet", ws_config.WS_DEFAULT_THEME), "items": list_themes()}

    if resource == "plugins":
        return 200, {"active": get_option("active_plugins", []), "items": list_plugins()}

    if resource == "users":
        p = ws_config.WS_TABLE_PREFIX
        rows = wsdb.query(f"SELECT ID, user_login, user_nicename, display_name, user_role FROM {p}users ORDER BY ID ASC")
        return 200, {"items": rows}

    if resource == "settings":
        if method == "GET":
            return 200, {
                "title": get_option("blogname", "Workshop"),
                "description": get_option("blogdescription", ""),
                "posts_per_page": int(get_option("posts_per_page", "10")),
                "active_theme": get_option("stylesheet", ws_config.WS_DEFAULT_THEME),
            }
        if method == "POST":
            if not current_user_can(current_user, "manage_options"):
                return 401, {"code": "rest_forbidden", "message": "Administrator access required."}
            data = body_data or {}
            if "title" in data:
                update_option("blogname", data["title"])
            if "description" in data:
                update_option("blogdescription", data["description"])
            return 200, {"updated": True}

    return 404, {"code": "rest_no_route", "message": f"No route found matching {path}"}


def _serialize_post(post: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": post["ID"],
        "date": post["post_date"],
        "slug": post["post_name"],
        "status": post["post_status"],
        "type": post["post_type"],
        "link": post["permalink"],
        "title": {"rendered": post["post_title"]},
        "content": {"rendered": post["post_content"]},
        "excerpt": {"rendered": post["excerpt_rendered"]},
        "author": post["post_author"],
        "author_name": post.get("author_name", "Workshop Admin"),
        "featured_image": post.get("featured_image", ""),
        "categories": post.get("categories", []),
        "tags": post.get("tags", []),
    }
