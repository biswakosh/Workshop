"""
Workshop Category Template Tags (`ws_includes/category_template.py`).
Python equivalent of WordPress `wp-includes/category-template.php`.
"""

from typing import Any
from ws_includes.category import get_categories
from ws_includes.formatting import esc_html, esc_url
from ws_includes.post_template import get_the_ID
from ws_includes.taxonomy import get_the_terms


def get_the_category(post_id: int | None = None) -> list[Any]:
    """Retrieve post categories."""
    pid = post_id or get_the_ID()
    if not pid:
        return []
    return get_the_terms(pid, "category")


def get_the_category_list(separator: str = ", ", parents: str = "", post_id: int | None = None) -> str:
    """Retrieve category list for a post in either HTML list or custom format."""
    cats = get_the_category(post_id)
    if not cats:
        return ""
    links = [f'<a href="/category/{esc_url(c.slug)}/" rel="category tag">{esc_html(c.name)}</a>' for c in cats]
    return separator.join(links)


def the_category(separator: str = ", ", parents: str = "", post_id: int | None = None) -> None:
    """Display the category list for a post."""
    print(get_the_category_list(separator, parents, post_id), end="")


def get_the_tags(post_id: int | None = None) -> list[Any]:
    """Retrieve the tags for a post."""
    pid = post_id or get_the_ID()
    if not pid:
        return []
    return get_the_terms(pid, "post_tag")


def get_the_tag_list(before: str = "", sep: str = ", ", after: str = "", post_id: int | None = None) -> str:
    """Retrieve a post's terms as a list with specified format."""
    tags = get_the_tags(post_id)
    if not tags:
        return ""
    links = [f'<a href="/tag/{esc_url(t.slug)}/" rel="tag">{esc_html(t.name)}</a>' for t in tags]
    return f"{before}{sep.join(links)}{after}"


def the_tags(before: str | None = None, sep: str = ", ", after: str = "") -> None:
    """Display the tags for a post."""
    b = before if before is not None else "Tags: "
    print(get_the_tag_list(b, sep, after), end="")


def wp_list_categories(args: dict[str, Any] | None = None) -> str:
    """Display or retrieve the HTML list of categories."""
    cats = get_categories(args)
    lis = "".join(f'<li class="cat-item cat-item-{c.term_id}"><a href="/category/{esc_url(c.slug)}/">{esc_html(c.name)}</a> ({c.count})</li>' for c in cats)
    return f'<ul class="categories">{lis}</ul>'


def wp_tag_cloud(args: dict[str, Any] | None = None) -> str:
    """Display a tag cloud."""
    from ws_includes.taxonomy import get_terms
    tags = get_terms({"taxonomy": "post_tag"})
    links = [f'<a href="/tag/{esc_url(t.slug)}/" class="tag-cloud-link" style="font-size: 10pt;">{esc_html(t.name)}</a>' for t in tags]
    return f'<div class="tagcloud">{" ".join(links)}</div>'


def single_cat_title(prefix: str = "", display: bool = True) -> str:
    """Display or retrieve page title for category archive."""
    title = f"{prefix}Category"
    if display:
        print(title, end="")
    return title


def single_tag_title(prefix: str = "", display: bool = True) -> str:
    """Display or retrieve page title for tag archive."""
    title = f"{prefix}Tag"
    if display:
        print(title, end="")
    return title
