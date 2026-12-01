"""
Workshop Multisite Bootstrap Loader (`ws_includes/ms_load.py`).
Python equivalent of `wp-includes/ms-load.php`.
"""

from ws_includes.ms_network import get_network
from ws_includes.ms_site import get_site


def get_current_site() -> dict[str, object]:
    net = get_network(1)
    return {"id": net.id, "domain": net.domain, "path": net.path, "site_name": net.site_name}


def ms_load_current_site_and_network() -> dict[str, object]:
    return {"site": get_site(1), "network": get_network(1)}
