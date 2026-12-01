"""
Workshop Multisite Site APIs (`ws_includes/ms_site.py`).
Python equivalent of `wp-includes/ms-site.php`.
"""

from ws_includes.class_ws_site import WS_Site


def get_site(site_id: int = 1) -> WS_Site:
    return WS_Site.get_instance(site_id)


def get_sites(args: dict | None = None) -> list[WS_Site]:
    from ws_includes.class_ws_site_query import WS_Site_Query

    return WS_Site_Query(args).get_sites()
