"""
Workshop PHP AI Client Package (`ws_includes/php_ai_client/__init__.py`).
Python equivalent of `wp-includes/php-ai-client/`.
"""

from ws_includes.php_ai_client.autoload import WS_AI_Client, register_ai_client_autoloader

__all__ = ["WS_AI_Client", "register_ai_client_autoloader"]
