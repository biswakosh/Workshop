"""
Workshop General Template Tags (`ws_includes/general_template.py`).
Python equivalent of WordPress `wp-includes/general-template.php`.
"""

from typing import Any
import ws_config
from ws_includes.db import get_option
from ws_includes.formatting import esc_attr, esc_html, esc_url
from ws_includes.hooks import apply_filters, do_action, render_enqueued_footer_assets, render_enqueued_head_assets

_query_context: dict[str, Any] = {
    "is_home": True,
    "is_front_page": True,
    "is_single": False,
    "is_page": False,
    "is_singular": False,
    "is_archive": False,
    "is_category": False,
    "is_tag": False,
    "is_tax": False,
    "is_search": False,
    "is_404": False,
}


def set_query_context(context: dict[str, Any]) -> None:
    """Set current conditional query context flags."""
    global _query_context
    _query_context.update(context)


def is_front_page() -> bool:
    return bool(_query_context.get("is_front_page", False))


def is_home() -> bool:
    return bool(_query_context.get("is_home", False))


def is_single() -> bool:
    return bool(_query_context.get("is_single", False))


def is_page() -> bool:
    return bool(_query_context.get("is_page", False))


def is_singular() -> bool:
    return is_single() or is_page() or bool(_query_context.get("is_singular", False))


def is_archive() -> bool:
    return bool(_query_context.get("is_archive", False))


def is_category() -> bool:
    return bool(_query_context.get("is_category", False))


def is_tag() -> bool:
    return bool(_query_context.get("is_tag", False))


def is_tax() -> bool:
    return bool(_query_context.get("is_tax", False))


def is_search() -> bool:
    return bool(_query_context.get("is_search", False))


def is_404() -> bool:
    return bool(_query_context.get("is_404", False))


def get_bloginfo(show: str = "name", filter: str = "raw") -> str:
    """Retrieve information about the current site."""
    info_map = {
        "name": str(get_option("blogname", "Workshop")),
        "description": str(get_option("blogdescription", "")),
        "url": str(get_option("siteurl", "http://localhost:3000")),
        "wpurl": str(get_option("siteurl", "http://localhost:3000")),
        "siteurl": str(get_option("siteurl", "http://localhost:3000")),
        "admin_email": str(get_option("admin_email", "admin@workshop-cms.org")),
        "charset": "UTF-8",
        "html_type": "text/html",
        "version": ws_config.WS_VERSION,
        "language": "en-US",
        "stylesheet_directory": f"/ws-content/themes/{get_option('stylesheet', ws_config.WS_DEFAULT_THEME)}",
        "template_directory": f"/ws-content/themes/{get_option('template', ws_config.WS_DEFAULT_THEME)}",
        "pingback_url": "/ws-xmlrpc",
        "atom_url": "/feed/atom",
        "rss2_url": "/feed",
    }
    res = info_map.get(show.lower(), info_map["name"])
    return apply_filters("bloginfo", res, show)


def bloginfo(show: str = "name") -> None:
    """Display information about the current site."""
    print(get_bloginfo(show), end="")


def wp_title(sep: str = "&raquo;", display: bool = True, seplocation: str = "right") -> str:
    """Display or retrieve page title for all areas of site."""
    from ws_includes.post_template import get_the_title
    site = get_bloginfo("name")
    if is_front_page():
        t = f"{site} {sep} {get_bloginfo('description')}"
    else:
        post_title = get_the_title()
        t = f"{post_title} {sep} {site}" if post_title else site
    if display:
        print(t, end="")
    return t


def language_attributes(doctype: str = "html") -> None:
    """Display the language attributes for the html tag."""
    print('lang="en-US"', end="")


def wp_head() -> None:
    """Fire the wp_head action and render enqueued header styles/scripts."""
    do_action("wp_head")
    assets = render_enqueued_head_assets()
    if assets:
        print(assets, end="")


def wp_footer() -> None:
    """Fire the wp_footer action and render enqueued footer scripts."""
    do_action("wp_footer")
    assets = render_enqueued_footer_assets()
    if assets:
        print(assets, end="")


def get_search_form(echo: bool = True) -> str:
    """Display or retrieve the search form."""
    html = """
    <form role="search" method="get" class="search-form" action="/">
      <label>
        <span class="screen-reader-text">Search for:</span>
        <input type="search" class="search-field" placeholder="Search &hellip;" value="" name="s" />
      </label>
      <input type="submit" class="search-submit" value="Search" />
    </form>
    """
    if echo:
        print(html, end="")
    return html


def is_user_logged_in(user: dict[str, Any] | None = None) -> bool:
    """Check if current visitor is a logged-in user."""
    return bool(user and user.get("ID"))


def wp_login_url(redirect: str = "") -> str:
    """Retrieve the login URL."""
    from urllib.parse import quote
    base = "/ws-login"
    return f"{base}?redirect_to={quote(redirect)}" if redirect else base


def wp_logout_url(redirect: str = "") -> str:
    """Retrieve the logout URL."""
    from urllib.parse import quote
    base = "/ws-login?action=logout"
    return f"{base}&redirect_to={quote(redirect)}" if redirect else base
