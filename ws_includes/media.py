"""
Workshop Media and Attachment APIs (`ws_includes/media.py`).
Python equivalent of WordPress `wp-includes/media.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.db import get_post_meta, update_post_meta, wsdb
from ws_includes.formatting import esc_attr, esc_html, esc_url
from ws_includes.post import get_post
from ws_includes.post_template import get_the_ID


def wp_get_attachment_url(attachment_id: int = 0) -> str:
    """Retrieve the URL for an attachment."""
    if not attachment_id:
        return ""
    p = ws_config.WS_TABLE_PREFIX
    row = wsdb.get_row(f"SELECT guid FROM {p}posts WHERE ID = ? AND post_type = 'attachment'", (attachment_id,))
    return str(row["guid"]) if row and row.get("guid") else ""


def wp_get_attachment_image_src(attachment_id: int, size: str = "thumbnail", icon: bool = False) -> Optional[list[Any]]:
    """Retrieve an image to represent an attachment."""
    url = wp_get_attachment_url(attachment_id)
    if not url:
        return None
    # [url, width, height, is_intermediate]
    return [url, 800, 600, False]


def wp_get_attachment_image(attachment_id: int, size: str = "thumbnail", icon: bool = False, attr: str | dict[str, str] = "") -> str:
    """Get an HTML img element representing an image attachment."""
    url = wp_get_attachment_url(attachment_id)
    if not url:
        return ""
    alt = str(get_post_meta(attachment_id, "_wp_attachment_image_alt", True) or "")
    custom_class = ""
    if isinstance(attr, dict):
        custom_class = attr.get("class", "")
        alt = attr.get("alt", alt)
    cls_attr = f' class="attachment-{esc_attr(size)} size-{esc_attr(size)} {esc_attr(custom_class)}"' if (size or custom_class) else ""
    return f'<img src="{esc_url(url)}"{cls_attr} alt="{esc_attr(alt)}" />'


def has_post_thumbnail(post: int | Any | None = None) -> bool:
    """Determine whether a post has an image attached."""
    pid = getattr(post, "ID", post) if post else get_the_ID()
    if not pid:
        return False
    thumb_id = str(get_post_meta(int(pid), "_thumbnail_id", True) or "").strip()
    return bool(thumb_id and thumb_id.isdigit())


def get_post_thumbnail_id(post: int | Any | None = None) -> int:
    """Retrieve the post thumbnail ID."""
    pid = getattr(post, "ID", post) if post else get_the_ID()
    if not pid:
        return 0
    thumb_id = str(get_post_meta(int(pid), "_thumbnail_id", True) or "").strip()
    return int(thumb_id) if thumb_id.isdigit() else 0


def set_post_thumbnail(post: int | Any, thumbnail_id: int) -> bool:
    """Set the post thumbnail."""
    pid = getattr(post, "ID", post)
    if not pid:
        return False
    update_post_meta(int(pid), "_thumbnail_id", str(thumbnail_id))
    return True


def get_the_post_thumbnail_url(post: int | Any | None = None, size: str = "post-thumbnail") -> str:
    """Retrieve that URL of the post thumbnail."""
    thumb_id = get_post_thumbnail_id(post)
    if thumb_id:
        return wp_get_attachment_url(thumb_id)
    # Fallback default featured image
    return "/ws-content/uploads/workshop-banner.jpg"


def get_the_post_thumbnail(post: int | Any | None = None, size: str = "post-thumbnail", attr: str | dict[str, str] = "") -> str:
    """Retrieve the post thumbnail image HTML."""
    thumb_id = get_post_thumbnail_id(post)
    if thumb_id:
        return wp_get_attachment_image(thumb_id, size=size, attr=attr)
    return ""


def the_post_thumbnail(size: str = "post-thumbnail", attr: str | dict[str, str] = "") -> None:
    """Display the post thumbnail."""
    print(get_the_post_thumbnail(None, size, attr), end="")
