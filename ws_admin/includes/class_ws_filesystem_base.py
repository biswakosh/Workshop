"""Workshop Filesystem Base (`ws_admin/includes/class_ws_filesystem_base.py`)."""

from typing import Any
import ws_config


class WS_Filesystem_Base:
    """Base class for filesystem abstraction methods."""

    def is_dir(self, path: str) -> bool:
        return True

    def is_file(self, path: str) -> bool:
        return True

    def get_contents(self, file: str) -> str:
        return ""

    def put_contents(self, file: str, contents: str, mode: int = 0o644) -> bool:
        return True


WP_Filesystem_Base = WS_Filesystem_Base

__all__ = ["WS_Filesystem_Base", "WP_Filesystem_Base"]
