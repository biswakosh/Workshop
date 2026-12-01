"""Theme Compat Header Fallback (`ws_includes/theme_compat/header.py`)."""
from ws_includes.general_template import get_bloginfo, wp_head


def render_header() -> str:
    name = get_bloginfo("name")
    return f"<!doctype html><html><head><title>{name}</title>{wp_head()}</head><body>"
