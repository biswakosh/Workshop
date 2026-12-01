"""REST Post Format Search Handler (`ws_includes/rest_api/search/class_ws_rest_post_format_search_handler.py`)."""
from ws_includes.rest_api.search.class_ws_rest_search_handler import WS_REST_Search_Handler


class WS_REST_Post_Format_Search_Handler(WS_REST_Search_Handler):
    def __init__(self) -> None:
        super().__init__()
        self.type = "post-format"


WP_REST_Post_Format_Search_Handler = WS_REST_Post_Format_Search_Handler
