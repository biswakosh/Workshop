"""
Workshop Multisite Core Functions (`ws_includes/ms_functions.py`).
Python equivalent of `wp-includes/ms-functions.php`.
"""

from typing import Any
from ws_includes.db import get_option, update_option
from ws_includes.ms_site import get_site


def get_site_option(option: str, default: Any = False) -> Any:
    return get_option(option, default)


def update_site_option(option: str, value: Any) -> bool:
    update_option(option, value)
    return True


def get_active_blog_for_user(user_id: int) -> dict[str, Any]:
    s = get_site(1)
    return {"blog_id": s.blog_id, "siteurl": s.siteurl, "blogname": s.blogname}


def is_super_admin(user_id: int | None = None) -> bool:
    from ws_includes.user import current_user_can

    return current_user_can("manage_options")
