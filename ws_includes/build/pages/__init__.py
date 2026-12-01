"""
Workshop Build Pages Registry (`ws_includes/build/pages/__init__.py`).
Python equivalent of `wp-includes/build/pages.php` and `wp-includes/build/pages/`.
"""

BUILD_PAGES = [
    {"slug": "font-library", "title": "Font Library", "route": "/ws-admin/font-library"},
    {"slug": "options-connectors", "title": "Connectors", "route": "/ws-admin/options-connectors"},
]


def get_registered_build_pages() -> list[dict[str, str]]:
    return list(BUILD_PAGES)


__all__ = ["BUILD_PAGES", "get_registered_build_pages"]
