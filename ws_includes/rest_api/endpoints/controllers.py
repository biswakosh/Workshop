"""
Workshop REST API Resource Controllers (`ws_includes/rest_api/endpoints/controllers.py`).
Python equivalents of `wp-includes/rest-api/endpoints/class-wp-rest-*-controller.php`.
"""

from typing import Any
from ws_includes.query import WS_Query, get_terms
from ws_includes.db import get_option, wsdb
import ws_config


class WS_REST_Controller:
    namespace: str = "ws/v2"
    rest_base: str = ""

    def get_items(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"items": []}


class WS_REST_Posts_Controller(WS_REST_Controller):
    rest_base = "posts"

    def get_items(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        q = WS_Query(post_type="post", posts_per_page=10)
        return {"items": q.posts, "total": q.found_posts}


class WS_REST_Users_Controller(WS_REST_Controller):
    rest_base = "users"

    def get_items(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        p = ws_config.WS_TABLE_PREFIX
        return {"items": wsdb.query(f"SELECT ID, user_login, display_name, user_role FROM {p}users")}


class WS_REST_Terms_Controller(WS_REST_Controller):
    rest_base = "terms"

    def get_items(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        tax = (request or {}).get("taxonomy", "category")
        return {"items": get_terms(tax)}


class WS_REST_Comments_Controller(WS_REST_Controller):
    rest_base = "comments"

    def get_items(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        p = ws_config.WS_TABLE_PREFIX
        return {"items": wsdb.query(f"SELECT * FROM {p}comments WHERE comment_approved='1' ORDER BY comment_ID DESC LIMIT 50")}


class WS_REST_Settings_Controller(WS_REST_Controller):
    rest_base = "settings"

    def get_items(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"title": get_option("blogname", "Workshop"), "description": get_option("blogdescription", "")}


WP_REST_Controller = WS_REST_Controller
WP_REST_Posts_Controller = WS_REST_Posts_Controller
WP_REST_Users_Controller = WS_REST_Users_Controller
WP_REST_Terms_Controller = WS_REST_Terms_Controller
WP_REST_Comments_Controller = WS_REST_Comments_Controller
WP_REST_Settings_Controller = WS_REST_Settings_Controller
