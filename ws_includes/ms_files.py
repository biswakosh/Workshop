"""
Workshop Multisite Media File Handler (`ws_includes/ms_files.py`).
Python equivalent of `wp-includes/ms-files.php`.
"""

from pathlib import Path
import ws_config


def get_ms_upload_path(rel_path: str) -> Path:
    clean = rel_path.lstrip("/")
    return ws_config.WS_CONTENT_DIR / "uploads" / clean
