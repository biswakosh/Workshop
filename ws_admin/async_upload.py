"""
Workshop Async Media Upload (`ws_admin/async_upload.py`).
Python equivalent of `wp-admin/async-upload.php`.
"""

import json
import os
import re
from typing import Any

import ws_config
from ws_includes.db import wsdb
from ws_includes.formatting import now_iso, slugify


def handle_async_upload(
    files: dict[str, dict[str, Any]],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    finfo = files.get("async-upload") or files.get("media_file") or files.get("file")
    if not finfo:
        return 400, "application/json; charset=utf-8", json.dumps({"success": False, "data": {"message": "No file uploaded."}}), {}

    fname = os.path.basename(finfo["filename"] or "upload.bin")
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "-", fname)
    ws_config.WS_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = ws_config.WS_UPLOADS_DIR / safe_name
    dest.write_bytes(finfo["data"])
    guid = f"/ws-content/uploads/{safe_name}"
    now = now_iso()
    p = ws_config.WS_TABLE_PREFIX
    att_id = wsdb.execute(
        f"""
        INSERT INTO {p}posts (
            post_author, post_date, post_date_gmt, post_content, post_title,
            post_excerpt, post_status, post_name, post_modified, post_modified_gmt,
            guid, post_type, post_mime_type
        ) VALUES (?, ?, ?, '', ?, '', 'inherit', ?, ?, ?, ?, 'attachment', ?)
        """,
        (current_user["ID"], now, now, safe_name, slugify(safe_name), now, now, guid, finfo.get("content_type", "application/octet-stream")),
    )
    return 200, "application/json; charset=utf-8", json.dumps({"success": True, "data": {"id": att_id, "url": guid, "title": safe_name}}), {}
