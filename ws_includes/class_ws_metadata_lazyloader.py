"""
Workshop Metadata Lazyloader (`ws_includes/class_ws_metadata_lazyloader.py`).
Python equivalent of `wp-includes/class-wp-metadata-lazyloader.php`.
"""

from typing import Any
from ws_includes.meta import get_metadata


class WS_Metadata_Lazyloader:
    """Queues object IDs for batched metadata loading."""

    def __init__(self) -> None:
        self.pending_objects: dict[str, set[int]] = {"post": set(), "term": set(), "comment": set(), "user": set()}

    def queue_objects(self, object_type: str, object_ids: list[int]) -> None:
        self.pending_objects.setdefault(object_type, set()).update(int(i) for i in object_ids)

    def reset_queue(self, object_type: str) -> None:
        self.pending_objects[object_type] = set()

    def lazyload_meta_callback(self, check: Any, object_id: int, meta_key: str, single: bool, meta_type: str) -> Any:
        ids = list(self.pending_objects.get(meta_type, set()))
        for oid in ids:
            get_metadata(meta_type, oid)
        self.reset_queue(meta_type)
        return check


WP_Metadata_Lazyloader = WS_Metadata_Lazyloader
