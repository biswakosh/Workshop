"""Image Editing Canvas (`ws_admin/includes/image_edit.py`)."""
from ws_includes.formatting import esc_attr, esc_html


def wp_image_editor(post_id: int, msg: str = "") -> str:
    return f'<div id="image-editor-{post_id}" class="ws-image-editor"><p>{esc_html(msg or "Image Editor")}</p></div>'
