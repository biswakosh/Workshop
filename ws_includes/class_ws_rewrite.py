"""
Workshop Rewrite Class (`ws_includes/class_ws_rewrite.py`).
Python equivalent of `wp-includes/class-wp-rewrite.php`.
"""

from ws_includes.rewrite import WS_Rewrite

WP_Rewrite = WS_Rewrite
__all__ = ["WS_Rewrite", "WP_Rewrite"]
