"""REST User Meta Fields (`ws_includes/rest_api/fields/class_ws_rest_user_meta_fields.py`)."""
from ws_includes.rest_api.fields.class_ws_rest_meta_fields import WS_REST_Meta_Fields


class WS_REST_User_Meta_Fields(WS_REST_Meta_Fields):
    def __init__(self) -> None:
        super().__init__("user")


WP_REST_User_Meta_Fields = WS_REST_User_Meta_Fields
