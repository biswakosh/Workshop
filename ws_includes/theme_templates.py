"""
Workshop Theme Templates Integration (`ws_includes/theme_templates.py`).
Python equivalent of `wp-includes/theme-templates.php`.
"""

from ws_includes.block_template_utils import get_block_templates


def ws_add_template_loader_filters() -> None:
    """Initialize block theme template loader filters."""
    pass


def get_page_templates(post_type: str = "page") -> dict[str, str]:
    templates = {}
    for tpl in get_block_templates():
        slug = tpl.get("slug", "")
        if slug:
            templates[slug] = tpl.get("title", slug)
    return templates


wp_add_template_loader_filters = ws_add_template_loader_filters
