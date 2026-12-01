"""REST Revision Meta Fields (`ws_includes/rest_api/fields/class_ws_rest_revision_meta_fields.py`)."""
from ws_includes.rest_api.fields.class_ws_rest_meta_fields import WS_REST_Meta_Fields


class WS_REST_Revision_Meta_Fields(WS_REST_Meta_Fields):
    def __init__(self, post_type: str = "post") -> None:
        super().__init__("post")
        self.post_type = post_type


WP_REST_Revision_Meta_Fields = WS_REST_Revision_Meta_Fields
