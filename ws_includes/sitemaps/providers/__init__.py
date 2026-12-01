"""Workshop Sitemaps Providers (`ws_includes/sitemaps/providers/__init__.py`)."""
from ws_includes.sitemaps.providers.class_ws_sitemaps_posts import WP_Sitemaps_Posts, WS_Sitemaps_Posts
from ws_includes.sitemaps.providers.class_ws_sitemaps_taxonomies import WP_Sitemaps_Taxonomies, WS_Sitemaps_Taxonomies
from ws_includes.sitemaps.providers.class_ws_sitemaps_users import WP_Sitemaps_Users, WS_Sitemaps_Users

__all__ = [
    "WS_Sitemaps_Posts",
    "WP_Sitemaps_Posts",
    "WS_Sitemaps_Taxonomies",
    "WP_Sitemaps_Taxonomies",
    "WS_Sitemaps_Users",
    "WP_Sitemaps_Users",
]
