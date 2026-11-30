"""
Workshop Widget APIs (`ws_includes/widgets.py`).
Python equivalent of WordPress `wp-includes/widgets.php`.
"""

from typing import Any, Callable

_registered_widgets: dict[str, dict[str, Any]] = {}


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
