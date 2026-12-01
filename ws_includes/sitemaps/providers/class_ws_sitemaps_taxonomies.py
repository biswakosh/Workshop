"""Sitemaps Taxonomies Provider (`ws_includes/sitemaps/providers/class_ws_sitemaps_taxonomies.py`)."""
from typing import Any
from ws_includes.taxonomy import get_terms


class WS_Sitemaps_Taxonomies:
    def __init__(self, taxonomy: str = "category") -> None:
        self.taxonomy = taxonomy

    def get_url_list(self, page_num: int = 1) -> list[dict[str, Any]]:
        terms = get_terms(self.taxonomy)
        return [{"loc": f"/{self.taxonomy}/{t.get('slug', '')}/", "lastmod": None} for t in terms]


WP_Sitemaps_Taxonomies = WS_Sitemaps_Taxonomies
