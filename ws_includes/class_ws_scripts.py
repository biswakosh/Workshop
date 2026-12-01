"""
Workshop Scripts Queue (`ws_includes/class_ws_scripts.py`).
Python equivalent of `wp-includes/class-wp-scripts.php` & `class.wp-scripts.php`.
"""

from ws_includes.class_ws_dependencies import WS_Dependencies


class WS_Scripts(WS_Dependencies):
    """Registers and queues JavaScript assets."""

    def __init__(self) -> None:
        super().__init__()
        self.base_url: str = "/ws-includes/"


WP_Scripts = WS_Scripts
