"""
Workshop Admin Menu Registry (`ws_admin/includes/menu.py`).
Python equivalent of `wp-admin/includes/menu.php`.
"""

from typing import Any
from ws_includes.hooks import registry


def add_menu_page(page_title: str, menu_title: str, capability: str, menu_slug: str, callback: Any = None, icon_url: str = "", position: int = 99) -> str:
    registry.add_menu_page(page_title, menu_title, capability, menu_slug, callback)
    return menu_slug


def remove_menu_page(menu_slug: str) -> bool:
    before = len(registry.admin_menus)
    registry.admin_menus[:] = [m for m in registry.admin_menus if m.get("menu_slug") != menu_slug]
    return len(registry.admin_menus) < before
