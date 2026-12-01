"""
Workshop Multisite Network APIs (`ws_includes/ms_network.py`).
Python equivalent of `wp-includes/ms-network.php`.
"""

from ws_includes.class_ws_network import WS_Network


def get_network(network_id: int = 1) -> WS_Network:
    return WS_Network.get_instance(network_id)
