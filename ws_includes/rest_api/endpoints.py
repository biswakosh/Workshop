"""
Workshop REST API Controller Base & Endpoints (`ws_includes/rest_api/endpoints.py`).
Python equivalent of `wp-includes/rest-api/endpoints/class-wp-rest-controller.php`.
"""

from typing import Any


class WS_REST_Controller:
    """Base class for Workshop REST API endpoint controllers."""

    namespace: str = "ws/v2"
    rest_base: str = ""

    def register_routes(self) -> None:
        pass

    def get_items(self, request: dict[str, Any]) -> dict[str, Any]:
        return {"items": []}

    def get_item(self, request: dict[str, Any]) -> dict[str, Any]:
        return {}


WP_REST_Controller = WS_REST_Controller
