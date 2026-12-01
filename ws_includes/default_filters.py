"""
Workshop Default Filters (`ws_includes/default_filters.py`).
Python equivalent of `wp-includes/default-filters.php`.
"""

from ws_includes.hooks import add_filter
from ws_includes.kses import wp_kses_post
from ws_includes.shortcodes import do_shortcode


def register_default_filters() -> None:
    add_filter("the_content", do_shortcode, 11)
    add_filter("comment_text", wp_kses_post, 10)
