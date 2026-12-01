"""Theme Compat Sidebar Fallback (`ws_includes/theme_compat/sidebar.py`)."""
from ws_includes.widgets import dynamic_sidebar


def render_sidebar() -> str:
    return '<aside id="sidebar">' + (dynamic_sidebar("sidebar-1") or "") + "</aside>"
