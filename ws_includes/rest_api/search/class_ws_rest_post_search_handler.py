"""REST Post Search Handler (`ws_includes/rest_api/search/class_ws_rest_post_search_handler.py`)."""
from typing import Any
from ws_includes.query import WS_Query
from ws_includes.rest_api.search.class_ws_rest_search_handler import WS_REST_Search_Handler


class WS_REST_Post_Search_Handler(WS_REST_Search_Handler):
    def __init__(self) -> None:
        super().__init__()
        self.type = "post"

    def search_items(self, request: dict[str, Any]) -> tuple[list[int], int]:
        query = str(request.get("search", ""))
        q = WS_Query(search=query, posts_per_page=int(request.get("per_page", 10)))
        return [int(p["ID"]) for p in q.posts], q.found_posts


WP_REST_Post_Search_Handler = WS_REST_Post_Search_Handler
