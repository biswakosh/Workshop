"""
Workshop Widget Factory (`ws_includes/class_ws_widget_factory.py`).
Python equivalent of `wp-includes/class-wp-widget-factory.php`.
"""

from typing import Any
from ws_includes.widgets import _registered_widgets, register_widget, unregister_widget


class WS_Widget_Factory:
    """Singleton-style factory tracking registered widget classes."""

    def __init__(self) -> None:
        self.widgets: dict[str, Any] = dict(_registered_widgets)

    def register(self, widget: Any) -> None:
        register_widget(widget)
        name = getattr(widget, "name", str(widget))
        self.widgets[name] = widget

    def unregister(self, widget: Any) -> None:
        unregister_widget(widget)
        name = getattr(widget, "name", str(widget))
        self.widgets.pop(name, None)


WP_Widget_Factory = WS_Widget_Factory
