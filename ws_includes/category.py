"""
Workshop Category APIs (`ws_includes/category.py`).
Python equivalent of WordPress `wp-includes/category.php`.
"""

from typing import Any, Optional
from ws_includes.class_ws_term import WS_Term
from ws_includes.taxonomy import get_term, get_terms


def get_category(category: int | str | WS_Term, output: str = "OBJECT", filter: str = "raw") -> Optional[Any]:
    """Retrieve category data given a category ID or category object."""
    return get_term(category, "category", output, filter)


def get_categories(args: dict[str, Any] | None = None) -> list[WS_Term]:
    """Retrieve list of category objects."""
    params = dict(args or {})
    params["taxonomy"] = "category"
    return get_terms(params)


def get_category_by_slug(slug: str) -> Optional[WS_Term]:
    """Retrieve category object by category slug."""
    t = get_term(slug, "category")
    return t if isinstance(t, WS_Term) else None


def get_cat_ID(cat_name: str) -> int:
    """Retrieve the ID of a category from its name."""
    cats = get_categories()
    for c in cats:
        if c.name.lower() == cat_name.lower():
            return c.term_id
    return 0


def get_cat_name(cat_id: int) -> str:
    """Retrieve the name of a category from its ID."""
    c = get_category(cat_id)
    return c.name if c else ""


def get_category_link(category: int | str | WS_Term) -> str:
    """Retrieve category link URL."""
    from ws_includes.link_template import get_category_link as _gcl
    return _gcl(category)
