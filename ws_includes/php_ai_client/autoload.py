"""
Workshop AI Client Autoloader (`ws_includes/php_ai_client/autoload.py`).
Python equivalent of `wp-includes/php-ai-client/autoload.php`.
"""

from ws_includes.php_ai_client.src import WS_AI_Client


def register_ai_client_autoloader() -> dict[str, str]:
    return {
        "Workshop\\AiClient\\": "ws_includes/php_ai_client/src/",
        "WordPress\\AiClient\\": "ws_includes/php_ai_client/src/",
        "WordPress\\AiClientDependencies\\": "ws_includes/php_ai_client/third_party/",
    }


__all__ = ["WS_AI_Client", "register_ai_client_autoloader"]
