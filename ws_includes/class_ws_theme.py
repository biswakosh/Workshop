"""
Workshop Theme Object Class (`ws_includes/class_ws_theme.py`).
Python equivalent of WordPress `wp-includes/class-wp-theme.php`.
"""

from pathlib import Path
from typing import Any, Optional
import ws_config
from ws_compat.php_bridge import parse_theme_headers


class WS_Theme:
    """Core class used to implement the Theme object."""

    def __init__(self, stylesheet: str, theme_root: Path | None = None) -> None:
        self.stylesheet = stylesheet
        self.theme_root = theme_root or ws_config.WS_THEMES_DIR
        self.dir = self.theme_root / stylesheet
        self.headers: dict[str, str] = {}
        if self.dir.is_dir():
            style_file = self.dir / "style.css"
            self.headers = parse_theme_headers(style_file)

    def get(self, header: str) -> str:
        return self.headers.get(header.lower().replace(" ", "_"), self.headers.get(header, ""))

    def get_stylesheet(self) -> str:
        return self.stylesheet

    def get_template(self) -> str:
        return self.headers.get("template", self.stylesheet)

    def get_stylesheet_directory(self) -> str:
        return str(self.dir)

    def get_stylesheet_directory_uri(self) -> str:
        return f"/ws-content/themes/{self.stylesheet}"

    def get_template_directory(self) -> str:
        return str(self.theme_root / self.get_template())

    def get_template_directory_uri(self) -> str:
        return f"/ws-content/themes/{self.get_template()}"

    def is_block_theme(self) -> bool:
        return (self.dir / "templates" / "index.html").exists() or (self.dir / "theme.json").exists()

    def exists(self) -> bool:
        return self.dir.is_dir()

    @property
    def name(self) -> str:
        return self.headers.get("name", self.stylesheet)

    @property
    def version(self) -> str:
        return self.headers.get("version", "1.0.0")

    @property
    def author(self) -> str:
        return self.headers.get("author", "Community Author")

    @property
    def description(self) -> str:
        return self.headers.get("description", "")


# WordPress compatibility alias
WP_Theme = WS_Theme
