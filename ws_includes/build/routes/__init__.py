"""
Workshop Build Routes Registry (`ws_includes/build/routes/__init__.py`).
Python equivalent of `wp-includes/build/routes.php` and `wp-includes/build/routes/`.
"""

from typing import Any, Callable

ROUTE_REGISTRY = [
    {"page": "font-library", "path": "/font-library", "name": "font-library"},
    {"page": "options-connectors", "path": "/options-connectors", "name": "options-connectors"},
]


def ws_register_page_routes(page_routes: list[dict[str, Any]], register_fn: Callable | None = None) -> list[dict[str, Any]]:
    registered = []
    for route in page_routes:
        if callable(register_fn):
            register_fn(route)
        registered.append(route)
    return registered


def get_build_routes_by_page() -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for route in ROUTE_REGISTRY:
        grouped.setdefault(route["page"], []).append(route)
    return grouped


wp_register_page_routes = ws_register_page_routes

__all__ = [
    "ROUTE_REGISTRY",
    "ws_register_page_routes",
    "wp_register_page_routes",
    "get_build_routes_by_page",
]
