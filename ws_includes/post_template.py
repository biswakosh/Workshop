"""
Workshop Post Template Tags (`ws_includes/post_template.py`).
Python equivalent of WordPress `wp-includes/post-template.php`.
"""

from typing import Any
from ws_includes.class_ws_post import WS_Post
from ws_includes.formatting import esc_attr, esc_html, esc_url, format_date
from ws_includes.hooks import apply_filters
from ws_includes.post import get_post

_current_loop_post: WS_Post | None = None


def setup_postdata(post: int | WS_Post | dict[str, Any]) -> None:
    """Set global post data for the loop."""
    global _current_loop_post
    p = get_post(post)
    _current_loop_post = p


def get_the_ID() -> int:
    """Retrieve the ID of the current item in the Workshop Loop."""
    return _current_loop_post.ID if _current_loop_post else 0


def the_ID() -> None:
    """Display the ID of the current item in the Workshop Loop."""
    print(get_the_ID(), end="")


def get_the_title(post: int | WS_Post | dict[str, Any] | None = None) -> str:
    """Retrieve the post title."""
    p = get_post(post) if post else _current_loop_post
    title = p.post_title if p else ""
    return apply_filters("the_title", title, p.ID if p else 0)


def the_title(before: str = "", after: str = "", echo: bool = True) -> str:
    """Display or retrieve the post title with optional markup."""
    title = get_the_title()
    if not title:
        return ""
    res = f"{before}{title}{after}"
    if echo:
        print(res, end="")
    return res


def get_the_content(more_link_text: str | None = None, strip_teaser: bool = False) -> str:
    """Retrieve the post content."""
    p = _current_loop_post
    content = p.post_content if p else ""
    return apply_filters("the_content", content)


def the_content(more_link_text: str | None = None, strip_teaser: bool = False) -> None:
    """Display the post content."""
    print(get_the_content(more_link_text, strip_teaser), end="")


def get_the_excerpt(post: int | WS_Post | dict[str, Any] | None = None) -> str:
    """Retrieve the post excerpt."""
    p = get_post(post) if post else _current_loop_post
    if not p:
        return ""
    if p.post_excerpt:
        exc = p.post_excerpt
    else:
        plain = p.post_content.split("<!-- /wp:")[0] if "<!-- /wp:" in p.post_content else p.post_content
        import re
        clean = re.sub(r"<[^>]+>", "", plain).strip()
        exc = (clean[:140] + "…") if len(clean) > 140 else clean
    return apply_filters("the_excerpt", exc)


def the_excerpt() -> None:
    """Display the post excerpt."""
    print(get_the_excerpt(), end="")


def get_the_permalink(post: int | WS_Post | dict[str, Any] | None = None) -> str:
    """Retrieve full permalink for current post or post ID."""
    p = get_post(post) if post else _current_loop_post
    if not p:
        return "/"
    if p.post_type == "page":
        link = f"/{p.post_name}/"
    else:
        link = f"/post/{p.post_name}/"
    return apply_filters("the_permalink", link, p)


def the_permalink() -> None:
    """Display the permalink for the current post."""
    print(get_the_permalink(), end="")


def get_the_date(format: str = "%B %d, %Y", post: int | WS_Post | dict[str, Any] | None = None) -> str:
    """Retrieve the date on which the post was written."""
    p = get_post(post) if post else _current_loop_post
    if not p:
        return ""
    return format_date(p.post_date, format)


def the_date(format: str = "%B %d, %Y", before: str = "", after: str = "", echo: bool = True) -> str:
    """Display or retrieve the date the current post was written."""
    d = get_the_date(format)
    res = f"{before}{d}{after}" if d else ""
    if echo:
        print(res, end="")
    return res


def get_the_time(format: str = "%H:%M", post: int | WS_Post | dict[str, Any] | None = None) -> str:
    """Retrieve the time at which the post was written."""
    p = get_post(post) if post else _current_loop_post
    return format_date(p.post_date, format) if p else ""


def the_time(format: str = "%H:%M") -> None:
    """Display the time at which the post was written."""
    print(get_the_time(format), end="")


def get_the_author() -> str:
    """Retrieve the author of the current post."""
    p = _current_loop_post
    if not p:
        return "Admin"
    from ws_includes.user import get_userdata
    u = get_userdata(p.post_author)
    return u.display_name if u else "Admin"


def the_author() -> None:
    """Display the name of the author of the current post."""
    print(get_the_author(), end="")


def get_body_class(classes: str | list[str] = "") -> list[str]:
    """Retrieve the list of classes for the body element."""
    base = ["ws-page", "logged-in"]
    if isinstance(classes, str) and classes:
        base.extend(classes.split())
    elif isinstance(classes, list):
        base.extend(classes)
    return apply_filters("body_class", base, classes)


def body_class(classes: str | list[str] = "") -> None:
    """Display the classes for the body element."""
    c_list = get_body_class(classes)
    print(f'class="{" ".join(c_list)}"', end="")


def get_post_class(classes: str | list[str] = "", post_id: int | None = None) -> list[str]:
    """Retrieve the list of classes for the post element."""
    p = get_post(post_id) if post_id else _current_loop_post
    base = ["post", f"post-{p.ID if p else 0}", f"type-{p.post_type if p else 'post'}", f"status-{p.post_status if p else 'publish'}"]
    if isinstance(classes, str) and classes:
        base.extend(classes.split())
    elif isinstance(classes, list):
        base.extend(classes)
    return apply_filters("post_class", base, classes, p.ID if p else 0)


def post_class(classes: str | list[str] = "", post_id: int | None = None) -> None:
    """Display the classes for the post div element."""
    c_list = get_post_class(classes, post_id)
    print(f'class="{" ".join(c_list)}"', end="")


def wp_link_pages(args: dict[str, Any] | None = None) -> str:
    """The formatted output of pagination links for divided posts."""
    return ""
