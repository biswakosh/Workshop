"""
Workshop Query Engine (`ws_includes/query.py`).
Python equivalent of WP_Query, get_posts, get_pages, get_categories, and permalink builders.
"""

from typing import Any, Optional

import ws_config
from ws_includes.db import get_option, get_post_meta, wsdb
from ws_includes.formatting import make_excerpt, slugify


def get_permalink(post: dict[str, Any]) -> str:
    if not post:
        return "/"
    post_type = post.get("post_type", "post")
    slug = post.get("post_name") or str(post.get("ID", ""))
    if post_type == "page":
        return f"/{slug}/"
    structure = get_option("permalink_structure", "/%postname%/")
    if structure == "/?p=%post_id%":
        return f"/?p={post['ID']}"
    if structure == "/%year%/%monthnum%/%postname%/":
        dt = (post.get("post_date") or "2026-01-01")[:7].replace("-", "/")
        return f"/{dt}/{slug}/"
    return f"/{slug}/"


def get_featured_image_url(post_id: int) -> str:
    thumb_id = get_post_meta(post_id, "_thumbnail_id", "")
    if thumb_id:
        p = ws_config.WS_TABLE_PREFIX
        media = wsdb.get_row(f"SELECT guid FROM {p}posts WHERE ID = ? AND post_type = 'attachment'", (int(thumb_id),))
        if media and media.get("guid"):
            return media["guid"]
    direct_url = get_post_meta(post_id, "_featured_image_url", "")
    return direct_url or ""


def get_post_terms(post_id: int, taxonomy: str = "category") -> list[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(
        f"""
        SELECT t.term_id, t.name, t.slug, tt.taxonomy, tt.term_taxonomy_id
        FROM {p}terms t
        JOIN {p}term_taxonomy tt ON t.term_id = tt.term_id
        JOIN {p}term_relationships tr ON tt.term_taxonomy_id = tr.term_taxonomy_id
        WHERE tr.object_id = ? AND tt.taxonomy = ?
        ORDER BY t.name ASC
        """,
        (post_id, taxonomy),
    )


def set_post_terms(post_id: int, term_ids: list[int], taxonomy: str = "category") -> None:
    p = ws_config.WS_TABLE_PREFIX
    # Remove old relationships for this taxonomy
    wsdb.execute(
        f"""
        DELETE FROM {p}term_relationships
        WHERE object_id = ? AND term_taxonomy_id IN (
            SELECT term_taxonomy_id FROM {p}term_taxonomy WHERE taxonomy = ?
        )
        """,
        (post_id, taxonomy),
    )
    for tid in term_ids:
        tt = wsdb.get_row(
            f"SELECT term_taxonomy_id FROM {p}term_taxonomy WHERE term_id = ? AND taxonomy = ?",
            (int(tid), taxonomy),
        )
        if tt:
            wsdb.execute(
                f"INSERT OR IGNORE INTO {p}term_relationships (object_id, term_taxonomy_id) VALUES (?, ?)",
                (post_id, tt["term_taxonomy_id"]),
            )
    recount_terms(taxonomy)


def recount_terms(taxonomy: Optional[str] = None) -> None:
    p = ws_config.WS_TABLE_PREFIX
    where = "WHERE tt.taxonomy = ?" if taxonomy else ""
    params = (taxonomy,) if taxonomy else ()
    rows = wsdb.query(f"SELECT tt.term_taxonomy_id FROM {p}term_taxonomy tt {where}", params)
    for row in rows:
        cnt = wsdb.get_var(
            f"""
            SELECT COUNT(*) FROM {p}term_relationships tr
            JOIN {p}posts po ON tr.object_id = po.ID
            WHERE tr.term_taxonomy_id = ? AND po.post_status = 'publish'
            """,
            (row["term_taxonomy_id"],),
        )
        wsdb.execute(
            f"UPDATE {p}term_taxonomy SET count = ? WHERE term_taxonomy_id = ?",
            (cnt or 0, row["term_taxonomy_id"]),
        )


def create_or_get_term(name: str, taxonomy: str = "category", description: str = "", parent: int = 0) -> int:
    p = ws_config.WS_TABLE_PREFIX
    slug = slugify(name)
    existing = wsdb.get_row(
        f"""
        SELECT t.term_id FROM {p}terms t
        JOIN {p}term_taxonomy tt ON t.term_id = tt.term_id
        WHERE (t.slug = ? OR t.name = ?) AND tt.taxonomy = ?
        """,
        (slug, name.strip(), taxonomy),
    )
    if existing:
        return existing["term_id"]
    term_row = wsdb.get_row(f"SELECT term_id FROM {p}terms WHERE slug = ?", (slug,))
    if term_row:
        term_id = term_row["term_id"]
    else:
        term_id = wsdb.execute(
            f"INSERT INTO {p}terms (name, slug) VALUES (?, ?)",
            (name.strip(), slug),
        )
    wsdb.execute(
        f"INSERT INTO {p}term_taxonomy (term_id, taxonomy, description, parent, count) VALUES (?, ?, ?, ?, 0)",
        (term_id, taxonomy, description, parent),
    )
    return term_id


_AUTHOR_CACHE: dict[int, dict[str, Any]] = {}


def enrich_post(post: dict[str, Any]) -> dict[str, Any]:
    p = ws_config.WS_TABLE_PREFIX
    author_id = int(post.get("post_author") or 0)
    if author_id in _AUTHOR_CACHE:
        author = _AUTHOR_CACHE[author_id]
    else:
        author = wsdb.get_row(f"SELECT ID, user_login, display_name, user_nicename, avatar_url FROM {p}users WHERE ID = ?", (author_id,))
        if author:
            _AUTHOR_CACHE[author_id] = author
    post["author_name"] = author["display_name"] if author else "Workshop Admin"
    post["author_login"] = author["user_login"] if author else "admin"
    post["permalink"] = get_permalink(post)
    post["featured_image"] = get_featured_image_url(post["ID"])
    post["categories"] = get_post_terms(post["ID"], "category")
    post["tags"] = get_post_terms(post["ID"], "post_tag")
    post["excerpt_rendered"] = post["post_excerpt"] or make_excerpt(post["post_content"])
    return post


class WS_Query:
    """Workshop Query class (Python equivalent of WP_Query)."""

    def __init__(
        self,
        post_type: str = "post",
        post_status: str = "publish",
        posts_per_page: int = 10,
        paged: int = 1,
        category_slug: str = "",
        tag_slug: str = "",
        author_id: Optional[int] = None,
        search: str = "",
        order: str = "DESC",
    ) -> None:
        p = ws_config.WS_TABLE_PREFIX
        where = ["po.post_type = ?"]
        params: list[Any] = [post_type]

        if post_status and post_status != "any":
            where.append("po.post_status = ?")
            params.append(post_status)
        else:
            where.append("po.post_status != 'trash'")

        if search:
            where.append("(po.post_title LIKE ? OR po.post_content LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like])

        if author_id:
            where.append("po.post_author = ?")
            params.append(author_id)

        joins = ""
        if category_slug:
            joins += f"""
                JOIN {p}term_relationships tr_cat ON po.ID = tr_cat.object_id
                JOIN {p}term_taxonomy tt_cat ON tr_cat.term_taxonomy_id = tt_cat.term_taxonomy_id AND tt_cat.taxonomy = 'category'
                JOIN {p}terms t_cat ON tt_cat.term_id = t_cat.term_id AND t_cat.slug = ?
            """
            params.insert(0, category_slug)

        if tag_slug:
            joins += f"""
                JOIN {p}term_relationships tr_tag ON po.ID = tr_tag.object_id
                JOIN {p}term_taxonomy tt_tag ON tr_tag.term_taxonomy_id = tt_tag.term_taxonomy_id AND tt_tag.taxonomy = 'post_tag'
                JOIN {p}terms t_tag ON tt_tag.term_id = t_tag.term_id AND t_tag.slug = ?
            """
            params.insert(0, tag_slug)

        where_sql = " AND ".join(where)
        direction = "ASC" if order.upper() == "ASC" else "DESC"

        total_sql = f"SELECT COUNT(DISTINCT po.ID) FROM {p}posts po {joins} WHERE {where_sql}"
        self.found_posts = int(wsdb.get_var(total_sql, tuple(params)) or 0)
        self.posts_per_page = max(1, posts_per_page)
        self.current_page = max(1, paged)
        self.max_num_pages = max(1, (self.found_posts + self.posts_per_page - 1) // self.posts_per_page)

        offset = (self.current_page - 1) * self.posts_per_page
        query_sql = f"""
            SELECT DISTINCT po.* FROM {p}posts po
            {joins}
            WHERE {where_sql}
            ORDER BY po.post_date {direction}, po.ID {direction}
            LIMIT ? OFFSET ?
        """
        rows = wsdb.query(query_sql, tuple(params) + (self.posts_per_page, offset))
        self.posts = [enrich_post(r) for r in rows]


def get_post_by_slug(slug: str, post_types: tuple[str, ...] = ("post", "page")) -> Optional[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    placeholders = ",".join("?" for _ in post_types)
    row = wsdb.get_row(
        f"SELECT * FROM {p}posts WHERE post_name = ? AND post_type IN ({placeholders}) AND post_status = 'publish' LIMIT 1",
        (slug, *post_types),
    )
    return enrich_post(row) if row else None


def get_post_by_id(post_id: int) -> Optional[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    row = wsdb.get_row(f"SELECT * FROM {p}posts WHERE ID = ?", (post_id,))
    return enrich_post(row) if row else None


def get_terms(taxonomy: str = "category") -> list[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(
        f"""
        SELECT t.term_id, t.name, t.slug, tt.term_taxonomy_id, tt.taxonomy, tt.description, tt.parent, tt.count
        FROM {p}terms t
        JOIN {p}term_taxonomy tt ON t.term_id = tt.term_id
        WHERE tt.taxonomy = ?
        ORDER BY t.name ASC
        """,
        (taxonomy,),
    )


def get_comments_for_post(post_id: int, approved_only: bool = True) -> list[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    cond = "AND comment_approved = '1'" if approved_only else ""
    return wsdb.query(
        f"SELECT * FROM {p}comments WHERE comment_post_ID = ? {cond} ORDER BY comment_date ASC",
        (post_id,),
    )
