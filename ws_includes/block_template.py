"""
Workshop Block Template Resolution (`ws_includes/block_template.py`).
Python equivalent of `wp-includes/block-template.php`.
"""

from ws_includes.block_template_utils import get_block_template, get_block_templates
from ws_includes.blocks import do_blocks


def get_the_block_template_html(template_slug: str = "index") -> str:
    """Resolve and render a block template by slug."""
    tpl = get_block_template(template_slug)
    if tpl and tpl.get("content"):
        return do_blocks(str(tpl["content"]))
    return ""


__all__ = ["get_block_template", "get_block_templates", "get_the_block_template_html"]
