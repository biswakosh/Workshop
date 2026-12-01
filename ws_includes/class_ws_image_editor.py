"""
Workshop Base Image Editor (`ws_includes/class_ws_image_editor.py`).
Python equivalent of `wp-includes/class-wp-image-editor.php`.
"""

from pathlib import Path
from typing import Any


class WS_Image_Editor:
    """Base image manipulation editor."""

    def __init__(self, file_path: str | Path) -> None:
        self.file = str(file_path)
        self.size = {"width": 0, "height": 0}
        self.mime_type = "image/png"

    def load(self) -> bool:
        return Path(self.file).is_file()

    def get_size(self) -> dict[str, int]:
        return dict(self.size)

    def resize(self, max_w: int | None, max_h: int | None, crop: bool = False) -> bool:
        if max_w:
            self.size["width"] = int(max_w)
        if max_h:
            self.size["height"] = int(max_h)
        return True

    def save(self, destfilename: str | None = None, mime_type: str | None = None) -> dict[str, Any]:
        target = destfilename or self.file
        return {"path": target, "file": Path(target).name, "width": self.size["width"], "height": self.size["height"], "mime-type": mime_type or self.mime_type}


WP_Image_Editor = WS_Image_Editor
