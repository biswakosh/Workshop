"""
Workshop Widget APIs (`ws_includes/widgets/__init__.py`).
Python equivalent of `wp-includes/widgets.php` and `wp-includes/widgets/`.
"""

from typing import Any
from ws_includes.widgets.core_widgets import (
    WP_Widget,
    WP_Widget_Categories,
    WP_Widget_Custom_HTML,
    WP_Widget_Recent_Posts,
    WP_Widget_Search,
    WS_Widget,
    WS_Widget_Categories,
    WS_Widget_Custom_HTML,
    WS_Widget_Recent_Posts,
    WS_Widget_Search,
)

_registered_widgets: dict[str, dict[str, Any]] = {
    "WS_Widget_Search": {"class": WS_Widget_Search},
    "WS_Widget_Recent_Posts": {"class": WS_Widget_Recent_Posts},
    "WS_Widget_Categories": {"class": WS_Widget_Categories},
    "WS_Widget_Custom_HTML": {"class": WS_Widget_Custom_HTML},
}


def register_widget(widget_class: Any) -> None:
    """Register a widget."""
    name = getattr(widget_class, "name", str(widget_class))
    _registered_widgets[name] = {"class": widget_class}


def unregister_widget(widget_class: Any) -> None:
    """Unregister a widget."""
    name = getattr(widget_class, "name", str(widget_class))
    if name in _registered_widgets:
        del _registered_widgets[name]


def dynamic_sidebar(index: str = "sidebar-1") -> bool:
    """Display dynamic sidebar."""
    from ws_compat.php_bridge import render_widgets_html
    print(render_widgets_html(), end="")
    return True


def is_active_sidebar(index: str = "sidebar-1") -> bool:
    """Check whether sidebar is active."""
    return True
