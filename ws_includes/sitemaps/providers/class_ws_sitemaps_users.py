"""Sitemaps Users Provider (`ws_includes/sitemaps/providers/class_ws_sitemaps_users.py`)."""
from typing import Any
from ws_includes.user import get_users


class WS_Sitemaps_Users:
    def get_url_list(self, page_num: int = 1) -> list[dict[str, Any]]:
        users = get_users()
        return [{"loc": f"/author/{u.user_nicename}/", "lastmod": None} for u in users]


WP_Sitemaps_Users = WS_Sitemaps_Users
