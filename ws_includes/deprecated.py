"""
Workshop Deprecated Core Functions (`ws_includes/deprecated.py`).
Python equivalent of `wp-includes/deprecated.php`.
"""

from typing import Any
from ws_includes.general_template import get_bloginfo
from ws_includes.post import get_posts


def get_settings(setting: str) -> Any:
    from ws_includes.db import get_option

    return get_option(setting)


def get_all_category_ids() -> list[int]:
    from ws_includes.category import get_categories

    return [int(c["term_id"]) for c in get_categories() if "term_id" in c]


def get_archives_link(url: str, text: str) -> str:
    return f'<li><a href="{url}">{text}</a></li>'


def get_author_name(user_id: int) -> str:
    from ws_includes.author_template import get_the_author_meta

    return str(get_the_author_meta("display_name", user_id))


def wp_get_single_post(post_id: int = 0) -> dict[str, Any] | None:
    posts = get_posts({"include": [post_id]}) if post_id else []
    return posts[0] if posts else None


def get_blogname() -> str:
    return get_bloginfo("name")
