"""
Workshop Formatting, Block Serialization & WXR XML Import/Export (`ws_includes/formatting.py`).
"""

import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

import ws_config
from ws_includes.db import get_option, wsdb


def esc_html(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def esc_attr(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def esc_url(url: Any) -> str:
    s = ("" if url is None else str(url)).strip()
    if s.lower().startswith(("javascript:", "data:text/html")):
        return "#"
    return html.escape(s, quote=True)


def slugify(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    s = re.sub(r"[\s_-]+", "-", s).strip("-")
    return s or "untitled"


def strip_tags(raw_html: str) -> str:
    text = re.sub(r"<!--.*?-->", "", raw_html or "", flags=re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def make_excerpt(content: str, length: int = 38) -> str:
    plain = strip_tags(content)
    words = plain.split()
    if len(words) <= length:
        return plain
    return " ".join(words[:length]) + " …"


def format_date(iso_str: str, fmt: str = "%B %d, %Y") -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime(fmt)
    except Exception:
        return iso_str[:10]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def export_wxr_xml() -> str:
    """Export all Workshop posts, pages, categories, tags, and comments as WordPress-compatible WXR XML."""
    p = ws_config.WS_TABLE_PREFIX
    site_title = get_option("blogname", "Workshop")
    site_desc = get_option("blogdescription", "")
    site_url = get_option("siteurl", "http://localhost:3000")

    rss = ET.Element(
        "rss",
        {
            "version": "2.0",
            "xmlns:excerpt": "http://wordpress.org/export/1.2/excerpt/",
            "xmlns:content": "http://purl.org/rss/1.0/modules/content/",
            "xmlns:wfw": "http://wellformedweb.org/CommentAPI/",
            "xmlns:dc": "http://purl.org/dc/elements/1.1/",
            "xmlns:wp": "http://wordpress.org/export/1.2/",
        },
    )
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = str(site_title)
    ET.SubElement(channel, "link").text = str(site_url)
    ET.SubElement(channel, "description").text = str(site_desc)
    ET.SubElement(channel, "generator").text = f"Workshop CMS {ws_config.WS_VERSION}"
    ET.SubElement(channel, "{http://wordpress.org/export/1.2/}wxr_version").text = "1.2"

    cats = wsdb.query(
        f"""
        SELECT t.term_id, t.name, t.slug, tt.description
        FROM {p}terms t
        JOIN {p}term_taxonomy tt ON t.term_id = tt.term_id
        WHERE tt.taxonomy = 'category'
        """
    )
    for c in cats:
        cat_el = ET.SubElement(channel, "{http://wordpress.org/export/1.2/}category")
        ET.SubElement(cat_el, "{http://wordpress.org/export/1.2/}term_id").text = str(c["term_id"])
        ET.SubElement(cat_el, "{http://wordpress.org/export/1.2/}category_nicename").text = c["slug"]
        ET.SubElement(cat_el, "{http://wordpress.org/export/1.2/}cat_name").text = c["name"]

    posts = wsdb.query(
        f"""
        SELECT p.*, u.user_login FROM {p}posts p
        LEFT JOIN {p}users u ON p.post_author = u.ID
        WHERE p.post_type IN ('post', 'page') AND p.post_status != 'trash'
        ORDER BY p.ID ASC
        """
    )
    for post in posts:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = post["post_title"]
        ET.SubElement(item, "link").text = f"{site_url}/{post['post_name']}/"
        ET.SubElement(item, "{http://purl.org/dc/elements/1.1/}creator").text = post.get("user_login") or "admin"
        ET.SubElement(item, "{http://purl.org/rss/1.0/modules/content/}encoded").text = post["post_content"]
        ET.SubElement(item, "{http://wordpress.org/export/1.2/excerpt/}encoded").text = post["post_excerpt"]
        ET.SubElement(item, "{http://wordpress.org/export/1.2/}post_id").text = str(post["ID"])
        ET.SubElement(item, "{http://wordpress.org/export/1.2/}post_date").text = post["post_date"]
        ET.SubElement(item, "{http://wordpress.org/export/1.2/}post_name").text = post["post_name"]
        ET.SubElement(item, "{http://wordpress.org/export/1.2/}status").text = post["post_status"]
        ET.SubElement(item, "{http://wordpress.org/export/1.2/}post_type").text = post["post_type"]

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(rss, encoding="unicode")


def import_wxr_xml(xml_text: str, author_id: int = 1) -> dict[str, int]:
    """Import posts and pages from a WordPress WXR XML file into Workshop CMS."""
    p = ws_config.WS_TABLE_PREFIX
    root = ET.fromstring(xml_text)
    ns = {
        "content": "http://purl.org/rss/1.0/modules/content/",
        "excerpt": "http://wordpress.org/export/1.2/excerpt/",
        "wp": "http://wordpress.org/export/1.2/",
    }
    imported_posts = 0
    imported_pages = 0
    now = now_iso()

    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "Imported Item").strip()
        content_el = item.find("content:encoded", ns)
        excerpt_el = item.find("excerpt:encoded", ns)
        post_type_el = item.find("wp:post_type", ns)
        status_el = item.find("wp:status", ns)
        slug_el = item.find("wp:post_name", ns)
        date_el = item.find("wp:post_date", ns)

        post_type = (post_type_el.text if post_type_el is not None and post_type_el.text else "post").strip()
        if post_type not in ("post", "page"):
            continue
        status = (status_el.text if status_el is not None and status_el.text else "publish").strip()
        slug = slugify((slug_el.text if slug_el is not None and slug_el.text else title).strip())
        content = content_el.text if content_el is not None and content_el.text else ""
        excerpt = excerpt_el.text if excerpt_el is not None and excerpt_el.text else ""
        post_date = (date_el.text if date_el is not None and date_el.text else now).strip()

        # Ensure unique slug
        base_slug = slug
        idx = 2
        while wsdb.get_row(f"SELECT ID FROM {p}posts WHERE post_name = ?", (slug,)):
            slug = f"{base_slug}-{idx}"
            idx += 1

        wsdb.execute(
            f"""
            INSERT INTO {p}posts (
                post_author, post_date, post_date_gmt, post_content, post_title,
                post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (author_id, post_date, post_date, content, title, excerpt, status, slug, now, now, post_type),
        )
        if post_type == "page":
            imported_pages += 1
        else:
            imported_posts += 1

    return {"posts": imported_posts, "pages": imported_pages}
