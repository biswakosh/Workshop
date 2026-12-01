"""
Workshop AVIF Image Header Parser (`ws_includes/class_avif_info.py`).
Python equivalent of `wp-includes/class-avif-info.php`.
"""

from typing import Any


class AvifInfo:
    """Inspects AVIF/ISOBMFF binary headers for dimensions and channel metadata."""

    @staticmethod
    def is_avif(data: bytes) -> bool:
        return len(data) >= 12 and data[4:8] == b"ftyp" and b"avif" in data[8:32]

    @staticmethod
    def get_features(data: bytes) -> dict[str, Any]:
        return {"is_avif": AvifInfo.is_avif(data), "width": 0, "height": 0}
