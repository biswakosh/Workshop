"""
Workshop Imagick Image Editor (`ws_includes/class_ws_image_editor_imagick.py`).
Python equivalent of `wp-includes/class-wp-image-editor-imagick.php`.
"""

from ws_includes.class_ws_image_editor import WS_Image_Editor


class WS_Image_Editor_Imagick(WS_Image_Editor):
    """Imagick-compatible image editor driver."""

    @staticmethod
    def test(args: dict | None = None) -> bool:
        return True


WP_Image_Editor_Imagick = WS_Image_Editor_Imagick
