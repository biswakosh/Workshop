"""
Workshop Blog Header (`ws_blog_header.py`).
Python equivalent of WordPress `wp-blog-header.php`.

Loads the Workshop environment and template renderer for frontend requests.
"""

from typing import Any, Optional
from urllib.parse import quote

from ws_load import load_workshop
from ws_compat.theme_engine import render_frontend_page
from ws_includes.db import get_option
from ws_includes.hooks import apply_filters, do_action
from ws_includes.query import WS_Query, get_post_by_id, get_post_by_slug


def ws_main(
    path: str,
    query: dict[str, str],
    current_user: Optional[dict[str, Any]] = None,
    use_themes: bool = True,
) -> tuple[int, str, str, dict[str, str]]:
    """
    Execute the main Workshop frontend query and render via template loader.
    Mirrors `wp()` + `template-loader.php` inside `wp-blog-header.php`.
    """
    load_workshop()
    from ws_includes.db import is_site_installed
    if not is_site_installed():
        return 302, "text/html", "", {"Location": "/ws-admin/install"}
    do_action("ws", path, query)

    if not use_themes:
        return 200, "text/html; charset=utf-8", "", {}

    per_page = int(get_option("posts_per_page", "6") or 6)
    paged = int(query.get("paged", "1")) if str(query.get("paged", "1")).isdigit() else 1
    preview_theme = str(query.get("ws_theme_preview") or query.get("wp_theme_preview") or "").strip()

    # Plain permalink ?p=123
    if query.get("p", "").isdigit():
        post = get_post_by_id(int(query["p"]))
        if post:
            q = WS_Query(posts_per_page=per_page)
            vtype = "page" if post["post_type"] == "page" else "single"
            return 200, "text/html; charset=utf-8", render_frontend_page(vtype, q, current_user, single_post=post, preview_theme=preview_theme), {}

    # Search ?s=...
    if query.get("s"):
        search_term = query["s"].strip()
        q = WS_Query(post_type="post", posts_per_page=per_page, paged=paged, search=search_term)
        return (
            200,
            "text/html; charset=utf-8",
            render_frontend_page("search", q, current_user, archive_title=f"Search Results for: {search_term}", preview_theme=preview_theme),
            {},
        )

    clean = path.strip("/")
    if not clean:
        if get_option("show_on_front", "posts") == "page":
            front_id = str(get_option("page_on_front", "0"))
            if front_id.isdigit() and int(front_id) > 0:
                front_page = get_post_by_id(int(front_id))
                if front_page:
                    q = WS_Query(posts_per_page=per_page)
                    return 200, "text/html; charset=utf-8", render_frontend_page("page", q, current_user, single_post=front_page, preview_theme=preview_theme), {}
        q = WS_Query(post_type="post", posts_per_page=per_page, paged=paged)
        return 200, "text/html; charset=utf-8", render_frontend_page("home", q, current_user, preview_theme=preview_theme), {}

    parts = clean.split("/")
    if parts[0] == "category" and len(parts) >= 2:
        slug = parts[1]
        q = WS_Query(post_type="post", posts_per_page=per_page, paged=paged, category_slug=slug)
        return (
            200,
            "text/html; charset=utf-8",
            render_frontend_page("archive", q, current_user, archive_title=f"Category: {slug.replace('-', ' ').title()}", preview_theme=preview_theme),
            {},
        )

    if parts[0] == "tag" and len(parts) >= 2:
        slug = parts[1]
        q = WS_Query(post_type="post", posts_per_page=per_page, paged=paged, tag_slug=slug)
        return (
            200,
            "text/html; charset=utf-8",
            render_frontend_page("archive", q, current_user, archive_title=f"Tag: {slug.replace('-', ' ').title()}", preview_theme=preview_theme),
            {},
        )

    # Single Post or Page by slug (including /YYYY/MM/slug/)
    target_slug = parts[-1]
    post = get_post_by_slug(target_slug)
    if post:
        q = WS_Query(posts_per_page=per_page)
        vtype = "page" if post["post_type"] == "page" else "single"
        return 200, "text/html; charset=utf-8", render_frontend_page(vtype, q, current_user, single_post=post, preview_theme=preview_theme), {}

    # Allow plugins to filter template routing before 404
    custom = apply_filters("ws_template_redirect", None, path, query, current_user)
    if custom is not None:
        return custom

    q = WS_Query(posts_per_page=per_page)
    return 404, "text/html; charset=utf-8", render_frontend_page("404", q, current_user, preview_theme=preview_theme), {}
