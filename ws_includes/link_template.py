"""
Workshop Link Template Tags (`ws_includes/link_template.py`).
Python equivalent of WordPress `wp-includes/link-template.php`.
"""

from typing import Any
from urllib.parse import quote
from ws_includes.class_ws_post import WS_Post
from ws_includes.db import get_option
from ws_includes.formatting import esc_html
from ws_includes.hooks import apply_filters
from ws_includes.post import get_post


def home_url(path: str = "", scheme: str | None = None) -> str:
    """Retrieve the URL for the current site where front end is available."""
    url = str(get_option("home", get_option("siteurl", "http://localhost:3000"))).rstrip("/")
    if path and not path.startswith("/"):
        path = "/" + path
    return f"{url}{path}"


def site_url(path: str = "", scheme: str | None = None) -> str:
    """Retrieve the URL for the current site where Workshop application is installed."""
    url = str(get_option("siteurl", "http://localhost:3000")).rstrip("/")
    if path and not path.startswith("/"):
        path = "/" + path
    return f"{url}{path}"


def admin_url(path: str = "", scheme: str | None = None) -> str:
    """Retrieve the URL to the admin area for the current site."""
    base = site_url("/ws-admin")
    if path and not path.startswith("/"):
        path = "/" + path
    return f"{base}{path}"


def includes_url(path: str = "", scheme: str | None = None) -> str:
    """Retrieve the URL to the includes directory."""
    base = site_url("/ws-includes")
    if path and not path.startswith("/"):
        path = "/" + path
    return f"{base}{path}"


def content_url(path: str = "", scheme: str | None = None) -> str:
    """Retrieve the URL to the content directory."""
    base = site_url("/ws-content")
    if path and not path.startswith("/"):
        path = "/" + path
    return f"{base}{path}"


def plugins_url(path: str = "", plugin: str = "") -> str:
    """Retrieve the absolute URL to the plugins directory or a specific plugin file."""
    base = site_url("/ws-content/plugins")
    if path and not path.startswith("/"):
        path = "/" + path
    return f"{base}{path}"


def get_permalink(post: int | WS_Post | dict[str, Any] | None = None, leavename: bool = False) -> str:
    """Retrieve full permalink for current post or post ID."""
    p = get_post(post)
    if not p:
        return "/"
    if p.post_type == "page":
        link = f"/{p.post_name}/"
    else:
        link = f"/post/{p.post_name}/"
    return apply_filters("the_permalink", link, p)


def get_post_permalink(post: int | WS_Post | dict[str, Any] | None = None) -> str:
    return get_permalink(post)


def get_page_link(post: int | WS_Post | dict[str, Any] | None = None) -> str:
    return get_permalink(post)


def get_category_link(category: int | dict[str, Any] | str) -> str:
    """Retrieve category link URL."""
    from ws_includes.taxonomy import get_term
    term = get_term(category, "category")
    slug = term.slug if term else str(category)
    return f"/category/{quote(slug)}/"


def get_tag_link(tag: int | dict[str, Any] | str) -> str:
    """Retrieve tag link URL."""
    from ws_includes.taxonomy import get_term
    term = get_term(tag, "post_tag")
    slug = term.slug if term else str(tag)
    return f"/tag/{quote(slug)}/"


def get_term_link(term: int | dict[str, Any] | str, taxonomy: str = "") -> str:
    """Retrieve link URL for a taxonomy term."""
    from ws_includes.taxonomy import get_term
    t = get_term(term, taxonomy)
    if not t:
        return "/"
    return f"/{quote(t.taxonomy)}/{quote(t.slug)}/"


def paginate_links(args: dict[str, Any] | None = None) -> str:
    """Retrieve paginated link list."""
    params = dict(args or {})
    total = int(params.get("total", 1))
    current = int(params.get("current", 1))
    base = str(params.get("base", "%_%"))
    if total <= 1:
        return ""
    links = []
    for i in range(1, total + 1):
        if i == current:
            links.append(f'<span aria-current="page" class="page-numbers current">{i}</span>')
        else:
            href = f"?paged={i}"
            links.append(f'<a class="page-numbers" href="{href}">{i}</a>')
    return f'<div class="nav-links">{" ".join(links)}</div>'


def next_posts_link(label: str | None = None, max_page: int = 0) -> None:
    """Display the next posts link."""
    lbl = label or "Older Entries &raquo;"
    print(f'<a href="?paged=2">{esc_html(lbl)}</a>', end="")


def previous_posts_link(label: str | None = None) -> None:
    """Display the previous posts link."""
    lbl = label or "&laquo; Newer Entries"
    print(f'<a href="?paged=1">{esc_html(lbl)}</a>', end="")
