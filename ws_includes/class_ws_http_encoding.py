"""
Workshop HTTP Encoding (`ws_includes/class_ws_http_encoding.py`).
Python equivalent of `wp-includes/class-wp-http-encoding.php`.
"""

import gzip
import zlib


class WS_Http_Encoding:
    """Handles gzip/deflate HTTP content encoding and decoding."""

    @staticmethod
    def compress(raw: str | bytes, level: int = 9) -> bytes:
        data = raw.encode("utf-8") if isinstance(raw, str) else raw
        return zlib.compress(data, level)

    @staticmethod
    def decompress(compressed: bytes) -> bytes:
        try:
            return gzip.decompress(compressed)
        except Exception:
            try:
                return zlib.decompress(compressed)
            except Exception:
                return compressed

    @staticmethod
    def is_available() -> bool:
        return True


WP_Http_Encoding = WS_Http_Encoding
