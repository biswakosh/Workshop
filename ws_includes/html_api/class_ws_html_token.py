"""HTML Token (`ws_includes/html_api/class_ws_html_token.py`)."""


class WS_HTML_Token:
    """Represents a parsed HTML tag token in WS_HTML_Processor."""

    def __init__(self, bookmark_name: str = "", node_name: str = "", has_self_closing_flag: bool = False) -> None:
        self.bookmark_name = bookmark_name
        self.node_name = node_name
        self.has_self_closing_flag = has_self_closing_flag


WP_HTML_Token = WS_HTML_Token
