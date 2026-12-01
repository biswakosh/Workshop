"""
Workshop HTML API Package (`ws_includes/html_api/__init__.py`).
Python equivalent of `wp-includes/html-api/`.
"""

from ws_includes.html_api.class_ws_html_tag_processor import (
    WP_HTML_Processor,
    WP_HTML_Tag_Processor,
    WS_HTML_Tag_Processor,
)

__all__ = ["WS_HTML_Tag_Processor", "WP_HTML_Tag_Processor", "WP_HTML_Processor"]
