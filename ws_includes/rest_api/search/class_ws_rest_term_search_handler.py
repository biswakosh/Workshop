"""REST Term Search Handler (`ws_includes/rest_api/search/class_ws_rest_term_search_handler.py`)."""
from typing import Any
from ws_includes.rest_api.search.class_ws_rest_search_handler import WS_REST_Search_Handler
from ws_includes.taxonomy import get_terms


class WS_REST_Term_Search_Handler(WS_REST_Search_Handler):
    def __init__(self) -> None:
        super().__init__()
        self.type = "term"

    def search_items(self, request: dict[str, Any]) -> tuple[list[int], int]:
        search = str(request.get("search", "")).lower()
        terms = get_terms("category")
        matched = [int(t["term_id"]) for t in terms if search in str(t.get("name", "")).lower()]
        return matched, len(matched)


WP_REST_Term_Search_Handler = WS_REST_Term_Search_Handler
