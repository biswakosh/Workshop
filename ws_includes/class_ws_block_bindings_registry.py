"""
Workshop Block Bindings Registry (`ws_includes/class_ws_block_bindings_registry.py`).
Python equivalent of `wp-includes/class-wp-block-bindings-registry.php`.
"""

from ws_includes.block_bindings import WP_Block_Bindings_Registry, WS_Block_Bindings_Registry

__all__ = ["WS_Block_Bindings_Registry", "WP_Block_Bindings_Registry"]
