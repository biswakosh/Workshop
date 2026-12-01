"""HTML Processor (`ws_includes/html_api/class_ws_html_processor.py`)."""
from ws_includes.html_api.class_ws_html_tag_processor import WS_HTML_Tag_Processor


class WS_HTML_Processor(WS_HTML_Tag_Processor):
    """Spec-aware HTML processor extending WS_HTML_Tag_Processor."""

    @classmethod
    def create_fragment(cls, html: str, context: str = "<body>") -> "WS_HTML_Processor":
        return cls(html)


WP_HTML_Processor = WS_HTML_Processor
