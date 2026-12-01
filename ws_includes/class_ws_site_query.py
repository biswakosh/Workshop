"""
Workshop Site Query Class (`ws_includes/class_ws_site_query.py`).
Python equivalent of `wp-includes/class-wp-site-query.php`.
"""

from typing import Any
from ws_includes.class_ws_site import WS_Site
from ws_includes.db import get_option


class WS_Site_Query:
    """Core class used for querying sites in Workshop Multisite."""

    def __init__(self, query: dict[str, Any] | None = None) -> None:
        self.query_vars = dict(query or {})
        raw_sites = get_option("ws_ms_sites", [])
        if isinstance(raw_sites, list) and raw_sites:
            self.sites = [WS_Site(s) if isinstance(s, dict) else WS_Site() for s in raw_sites]
        else:
            self.sites = [WS_Site()]
        self.found_sites = len(self.sites)

    def get_sites(self) -> list[WS_Site]:
        return self.sites


WP_Site_Query = WS_Site_Query
