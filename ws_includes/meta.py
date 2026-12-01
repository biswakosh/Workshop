"""
Workshop Metadata APIs (`ws_includes/meta.py`).
Python equivalent of WordPress `wp-includes/meta.php`.
"""

from typing import Any
import ws_config
from ws_includes.db import (
    delete_post_meta as _delete_post_meta,
    delete_user_meta as _delete_user_meta,
    get_post_meta as _get_post_meta,
    get_user_meta as _get_user_meta,
    update_post_meta as _update_post_meta,
    update_user_meta as _update_user_meta,
    wsdb,
)


def get_metadata(meta_type: str, object_id: int, meta_key: str = "", single: bool = False) -> Any:
    """Retrieve metadata for the specified object."""
    if meta_type == "post":
        return _get_post_meta(object_id, meta_key, single)
    elif meta_type == "user":
        return _get_user_meta(object_id, meta_key, single)
    p = ws_config.WS_TABLE_PREFIX
    tbl = f"{p}{meta_type}meta"
    try:
        col_id = f"{meta_type}_id"
        if meta_key:
            rows = wsdb.query(f"SELECT meta_value FROM {tbl} WHERE {col_id} = ? AND meta_key = ?", (object_id, meta_key))
            vals = [r["meta_value"] for r in rows]
            return vals[0] if (single and vals) else (vals if not single else "")
        else:
            rows = wsdb.query(f"SELECT meta_key, meta_value FROM {tbl} WHERE {col_id} = ?", (object_id,))
            res: dict[str, list[Any]] = {}
            for r in rows:
                res.setdefault(r["meta_key"], []).append(r["meta_value"])
            return res
    except Exception:
        return "" if single else []


def update_metadata(meta_type: str, object_id: int, meta_key: str, meta_value: Any, prev_value: Any = "") -> bool:
    """Update metadata for the specified object."""
    if meta_type == "post":
        _update_post_meta(object_id, meta_key, meta_value)
        return True
    elif meta_type == "user":
        _update_user_meta(object_id, meta_key, meta_value)
        return True
    return False


def add_metadata(meta_type: str, object_id: int, meta_key: str, meta_value: Any, unique: bool = False) -> bool:
    """Add metadata for the specified object."""
    return update_metadata(meta_type, object_id, meta_key, meta_value)


def delete_metadata(meta_type: str, object_id: int, meta_key: str, meta_value: Any = "", delete_all: bool = False) -> bool:
    """Delete metadata for the specified object."""
    if meta_type == "post":
        _delete_post_meta(object_id, meta_key)
        return True
    elif meta_type == "user":
        _delete_user_meta(object_id, meta_key)
        return True
    return False


def get_post_meta(post_id: int, key: str = "", single: bool = False) -> Any:
    return _get_post_meta(post_id, key, single)


def update_post_meta(post_id: int, meta_key: str, meta_value: Any, prev_value: Any = "") -> bool:
    _update_post_meta(post_id, meta_key, meta_value)
    return True


def delete_post_meta(post_id: int, meta_key: str, meta_value: Any = "") -> bool:
    _delete_post_meta(post_id, meta_key)
    return True


def add_post_meta(post_id: int, meta_key: str, meta_value: Any, unique: bool = False) -> bool:
    _update_post_meta(post_id, meta_key, meta_value)
    return True


def is_protected_meta(meta_key: str, meta_type: str = "") -> bool:
    """Determine whether a meta key is considered protected (prefixed with _)."""
    return bool(meta_key and meta_key.startswith("_"))

