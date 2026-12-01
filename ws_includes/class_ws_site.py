"""
Workshop Site Object (`ws_includes/class_ws_site.py`).
Python equivalent of `wp-includes/class-wp-site.php`.
"""

from typing import Any
from ws_includes.db import get_option


class WS_Site:
    """Core class representing a site in a single-site or multisite Workshop installation."""

    def __init__(self, site: dict[str, Any] | None = None) -> None:
        raw = site or {}
        self.blog_id: int = int(raw.get("blog_id", 1))
        self.domain: str = str(raw.get("domain", "localhost"))
        self.path: str = str(raw.get("path", "/"))
        self.site_id: int = int(raw.get("site_id", 1))
        self.registered: str = str(raw.get("registered", "2026-01-01 00:00:00"))
        self.last_updated: str = str(raw.get("last_updated", "2026-01-01 00:00:00"))
        self.public: int = int(raw.get("public", 1))
        self.archived: int = int(raw.get("archived", 0))
        self.deleted: int = int(raw.get("deleted", 0))

    @property
    def blogname(self) -> str:
        return str(get_option("blogname", "Workshop Site"))

    @property
    def siteurl(self) -> str:
        return str(get_option("siteurl", "http://localhost:3000"))

    @classmethod
    def get_instance(cls, site_id: int = 1) -> "WS_Site":
        return cls({"blog_id": site_id})


WP_Site = WS_Site
