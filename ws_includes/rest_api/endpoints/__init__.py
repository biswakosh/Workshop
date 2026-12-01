"""
Workshop REST API Endpoints Package (`ws_includes/rest_api/endpoints/__init__.py`).
Python equivalent of `wp-includes/rest-api/endpoints/`.
"""

from ws_includes.rest_api.endpoints.controllers import (
    WP_REST_Comments_Controller,
    WP_REST_Controller,
    WP_REST_Posts_Controller,
    WP_REST_Settings_Controller,
    WP_REST_Terms_Controller,
    WP_REST_Users_Controller,
    WS_REST_Comments_Controller,
    WS_REST_Controller,
    WS_REST_Posts_Controller,
    WS_REST_Settings_Controller,
    WS_REST_Terms_Controller,
    WS_REST_Users_Controller,
)

__all__ = [
    "WS_REST_Controller",
    "WS_REST_Posts_Controller",
    "WS_REST_Users_Controller",
    "WS_REST_Terms_Controller",
    "WS_REST_Comments_Controller",
    "WS_REST_Settings_Controller",
    "WP_REST_Controller",
    "WP_REST_Posts_Controller",
    "WP_REST_Users_Controller",
    "WP_REST_Terms_Controller",
    "WP_REST_Comments_Controller",
    "WP_REST_Settings_Controller",
]
