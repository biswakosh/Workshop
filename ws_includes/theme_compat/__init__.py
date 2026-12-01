"""Workshop Theme Compat Package (`ws_includes/theme_compat/__init__.py`)."""
from ws_includes.theme_compat.comments import render_comments
from ws_includes.theme_compat.embed import render_embed_template
from ws_includes.theme_compat.embed_404 import render_embed_404
from ws_includes.theme_compat.footer import render_footer
from ws_includes.theme_compat.footer_embed import render_footer_embed
from ws_includes.theme_compat.header import render_header
from ws_includes.theme_compat.header_embed import render_header_embed
from ws_includes.theme_compat.sidebar import render_sidebar

__all__ = [
    "render_header",
    "render_footer",
    "render_sidebar",
    "render_comments",
    "render_embed_template",
    "render_embed_404",
    "render_header_embed",
    "render_footer_embed",
]
