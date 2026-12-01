"""
Workshop URL Pattern Prefixer (`ws_includes/class_ws_url_pattern_prefixer.py`).
Python equivalent of `wp-includes/class-wp-url-pattern-prefixer.php`.
"""


class WS_URL_Pattern_Prefixer:
    """Prefixes relative URLPattern paths with site base path."""

    def __init__(self, base_path: str = "/") -> None:
        self.base_path = base_path.rstrip("/") or ""

    def prefix_path_pattern(self, pattern: str) -> str:
        clean = "/" + pattern.lstrip("/")
        return f"{self.base_path}{clean}" if self.base_path else clean


WP_URL_Pattern_Prefixer = WS_URL_Pattern_Prefixer
