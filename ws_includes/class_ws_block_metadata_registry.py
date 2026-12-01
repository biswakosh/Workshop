"""
Workshop Block Metadata Registry (`ws_includes/class_ws_block_metadata_registry.py`).
Python equivalent of `wp-includes/class-wp-block-metadata-registry.php`.
"""

import json
from pathlib import Path
from typing import Any


class WS_Block_Metadata_Registry:
    """Registry for block.json metadata collections."""

    _collections: dict[str, dict[str, Any]] = {}

    @classmethod
    def register_collection(cls, path: str | Path, manifest: str | Path) -> bool:
        manifest_path = Path(manifest)
        data: dict[str, Any] = {}
        if manifest_path.is_file():
            try:
                data = json.loads(manifest_path.read_text(encoding="utf-8", errors="ignore"))
            except Exception:
                data = {}
        cls._collections[str(path)] = data
        return True

    @classmethod
    def get_collection_metadata(cls, path: str | Path) -> dict[str, Any] | None:
        return cls._collections.get(str(path))


WP_Block_Metadata_Registry = WS_Block_Metadata_Registry
