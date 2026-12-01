"""Core Template Part Block (`ws_includes/blocks/template_part.py`)."""
from typing import Any
from ws_includes.block_template_utils import get_block_template


def render_block_core_template_part(attrs: dict[str, Any] | None = None, content: str = "") -> str:
    slug = str((attrs or {}).get("slug", "header"))
    tpl = get_block_template(slug, template_type="wp_template_part")
    inner = tpl.get("content", "") if tpl else content
    return f'<div class="ws-block-template-part wp-block-template-part">{inner}</div>'
