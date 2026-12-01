"""
Workshop Default Widgets (`ws_includes/default_widgets.py`).
Python equivalent of `wp-includes/default-widgets.php`.
"""

from ws_includes.widgets.core_widgets import (
    WS_Widget_Categories,
    WS_Widget_Custom_HTML,
    WS_Widget_Recent_Posts,
    WS_Widget_Search,
)


def ws_widgets_init() -> None:
    """Ensure default core widgets are registered."""
    from ws_includes.widgets import register_widget

    for cls in (WS_Widget_Search, WS_Widget_Recent_Posts, WS_Widget_Categories, WS_Widget_Custom_HTML):
        register_widget(cls)


wp_widgets_init = ws_widgets_init
