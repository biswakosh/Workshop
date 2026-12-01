"""
Workshop AI Client Scoped Dependencies (`ws_includes/php_ai_client/third_party/__init__.py`).
Python equivalent of `wp-includes/php-ai-client/third-party/`.
"""

from ws_includes.http import wp_remote_get, wp_remote_post

__all__ = ["wp_remote_get", "wp_remote_post"]
