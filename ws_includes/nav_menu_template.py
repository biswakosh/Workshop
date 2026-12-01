"""
Workshop Navigation Menu Template Helpers (`ws_includes/nav_menu_template.py`).
Python equivalent of `wp-includes/nav-menu-template.php`.
"""

from ws_includes.nav_menu import wp_get_nav_menu_items, wp_nav_menu


def walk_nav_menu_tree(items: list[dict], depth: int = 0) -> str:
    from ws_includes.class_walker_nav_menu import Walker_Nav_Menu

    return Walker_Nav_Menu().walk(items, depth)


__all__ = ["wp_nav_menu", "wp_get_nav_menu_items", "walk_nav_menu_tree"]
