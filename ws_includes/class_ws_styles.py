"""
Workshop Styles Queue (`ws_includes/class_ws_styles.py`).
Python equivalent of `wp-includes/class-wp-styles.php` & `class.wp-styles.php`.
"""

from ws_includes.class_ws_dependencies import WS_Dependencies


class WS_Styles(WS_Dependencies):
    """Registers and queues CSS stylesheet assets."""

    def __init__(self) -> None:
        super().__init__()
        self.base_url: str = "/ws-includes/"


WP_Styles = WS_Styles
