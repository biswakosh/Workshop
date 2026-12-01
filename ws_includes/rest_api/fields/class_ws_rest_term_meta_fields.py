"""REST Term Meta Fields (`ws_includes/rest_api/fields/class_ws_rest_term_meta_fields.py`)."""
from ws_includes.rest_api.fields.class_ws_rest_meta_fields import WS_REST_Meta_Fields


class WS_REST_Term_Meta_Fields(WS_REST_Meta_Fields):
    def __init__(self, taxonomy: str = "category") -> None:
        super().__init__("term")
        self.taxonomy = taxonomy


WP_REST_Term_Meta_Fields = WS_REST_Term_Meta_Fields
