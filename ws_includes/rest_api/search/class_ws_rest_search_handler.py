"""REST Search Handler Base (`ws_includes/rest_api/search/class_ws_rest_search_handler.py`)."""
from typing import Any


class WS_REST_Search_Handler:
    def __init__(self) -> None:
        self.type = "post"

    def search_items(self, request: dict[str, Any]) -> tuple[list[int], int]:
        return [], 0


WP_REST_Search_Handler = WS_REST_Search_Handler
