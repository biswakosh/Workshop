"""
Workshop Media Template Helpers (`ws_includes/media_template.py`).
Python equivalent of `wp-includes/media-template.php`.
"""

from ws_includes.media import wp_get_attachment_image, wp_get_attachment_url


def ws_print_media_templates() -> str:
    return '<script type="text/html" id="tmpl-ws-media-item"><div class="ws-media-item"></div></script>'


wp_print_media_templates = ws_print_media_templates
__all__ = ["ws_print_media_templates", "wp_print_media_templates", "wp_get_attachment_image", "wp_get_attachment_url"]
