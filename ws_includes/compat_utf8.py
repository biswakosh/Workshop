"""
Workshop UTF-8 Compatibility Helpers (`ws_includes/compat_utf8.py`).
Python equivalent of `wp-includes/compat-utf8.php`.
"""


def ws_is_valid_utf8(bytes_or_str: bytes | str) -> bool:
    if isinstance(bytes_or_str, str):
        try:
            bytes_or_str.encode("utf-8")
            return True
        except UnicodeEncodeError:
            return False
    try:
        bytes_or_str.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def ws_scrub_utf8(text: str) -> str:
    return text.encode("utf-8", errors="replace").decode("utf-8")


wp_is_valid_utf8 = ws_is_valid_utf8
wp_scrub_utf8 = ws_scrub_utf8
