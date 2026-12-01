"""
Workshop XML-RPC Server (`ws_includes/class_ws_xmlrpc_server.py`).
Python equivalent of `wp-includes/class-wp-xmlrpc-server.php`.
"""

from typing import Any
from ws_includes.post import get_posts
from ws_includes.version import ws_version


class WS_XMLRPC_Server:
    """Implements core XML-RPC methods (sayHello, getRecentPosts, newPost)."""

    def sayHello(self, args: Any = None) -> str:
        return f"Hello from Workshop XML-RPC ({ws_version})!"

    def ws_getRecentPosts(self, blog_id: int = 1, username: str = "", password: str = "", num_posts: int = 10) -> list[dict[str, Any]]:
        return get_posts({"numberposts": int(num_posts)})

    wp_getRecentPosts = ws_getRecentPosts


wp_xmlrpc_server = WS_XMLRPC_Server
