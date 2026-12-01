"""
Workshop Network Object (`ws_includes/class_ws_network.py`).
Python equivalent of `wp-includes/class-wp-network.php`.
"""

from typing import Any
from ws_includes.db import get_option


class WS_Network:
    """Core class representing a Multisite Network."""

    def __init__(self, network: dict[str, Any] | None = None) -> None:
        raw = network or {}
        self.id: int = int(raw.get("id", 1))
        self.domain: str = str(raw.get("domain", "localhost"))
        self.path: str = str(raw.get("path", "/"))
        self.site_name: str = str(raw.get("site_name", get_option("blogname", "Workshop Network")))
        self.blog_id: int = int(raw.get("blog_id", 1))

    @classmethod
    def get_instance(cls, network_id: int = 1) -> "WS_Network":
        return cls({"id": network_id})


WP_Network = WS_Network
