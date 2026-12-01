"""
Workshop Network Query Class (`ws_includes/class_ws_network_query.py`).
Python equivalent of `wp-includes/class-wp-network-query.php`.
"""

from typing import Any
from ws_includes.class_ws_network import WS_Network


class WS_Network_Query:
    """Core class used for querying multisite networks."""

    def __init__(self, query: dict[str, Any] | None = None) -> None:
        self.query_vars = dict(query or {})
        self.networks = [WS_Network()]
        self.found_networks = len(self.networks)

    def get_networks(self) -> list[WS_Network]:
        return self.networks


WP_Network_Query = WS_Network_Query
