"""
Workshop Build Package (`ws_includes/build/__init__.py`).
Python equivalent of `wp-includes/build/`.
"""

from ws_includes.build.constants import BUILD_CONSTANTS
from ws_includes.build.pages import get_registered_build_pages
from ws_includes.build.routes import get_build_routes_by_page, wp_register_page_routes, ws_register_page_routes
from ws_includes.build.scripts import BUILD_SCRIPTS

__all__ = [
    "BUILD_CONSTANTS",
    "BUILD_SCRIPTS",
    "get_registered_build_pages",
    "get_build_routes_by_page",
    "ws_register_page_routes",
    "wp_register_page_routes",
]
