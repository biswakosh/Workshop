"""Theme Compat Footer Fallback (`ws_includes/theme_compat/footer.py`)."""
from ws_includes.general_template import wp_footer


def render_footer() -> str:
    return f"{wp_footer()}</body></html>"
