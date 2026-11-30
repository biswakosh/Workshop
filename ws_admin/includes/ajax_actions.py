"""
Workshop Admin AJAX Handlers (`ws_admin/includes/ajax_actions.py`).
Python equivalent of `wp-admin/includes/ajax-actions.php`.
"""

import time
from typing import Any

import ws_config
from ws_compat.plugin_engine import toggle_plugin
from ws_includes.db import get_post_revisions, save_post_revision, update_option, wsdb
from ws_includes.formatting import esc_html, now_iso, slugify
from ws_includes.hooks import do_action
from ws_includes.query import WS_Query


def handle_ajax_action(action: str, data: dict[str, Any], current_user: dict[str, Any] | None) -> tuple[int, dict[str, Any]]:
    """Execute a registered Workshop Admin AJAX action and return (status_code, json_payload)."""
    if not current_user:
        return 401, {"success": False, "data": {"message": "Authentication required."}}

    p = ws_config.WS_TABLE_PREFIX

    if action == "heartbeat":
        return 200, {
            "success": True,
            "server_time": int(time.time()),
            "ws_auth_check": True,
            "user_id": current_user["ID"],
        }

    if action == "quick-draft":
        title = str(data.get("post_title", "")).strip() or "Quick Draft"
        content = str(data.get("content", "")).strip()
        now = now_iso()
        pid = wsdb.execute(
            f"""
            INSERT INTO {p}posts (
                post_author, post_date, post_date_gmt, post_content, post_title,
                post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type
            ) VALUES (?, ?, ?, ?, ?, '', 'draft', ?, ?, ?, 'post')
            """,
            (current_user["ID"], now, now, f"<!-- wp:paragraph --><p>{esc_html(content)}</p><!-- /wp:paragraph -->", title, slugify(title), now, now),
        )
        return 200, {"success": True, "data": {"ID": pid, "post_title": title, "post_status": "draft"}}

    if action == "inline-save":
        pid_raw = str(data.get("post_ID", ""))
        if not pid_raw.isdigit():
            return 400, {"success": False, "data": {"message": "Invalid post_ID."}}
        pid = int(pid_raw)
        title = str(data.get("post_title", "")).strip() or "Untitled"
        slug = slugify(str(data.get("post_name", "") or title))
        status = str(data.get("post_status", "publish"))
        now = now_iso()
        save_post_revision(pid, current_user["ID"], now)
        wsdb.execute(
            f"UPDATE {p}posts SET post_title = ?, post_name = ?, post_status = ?, post_modified = ?, post_modified_gmt = ? WHERE ID = ?",
            (title, slug, status, now, now, pid),
        )
        return 200, {"success": True, "data": {"ID": pid, "post_title": title, "post_name": slug, "post_status": status}}

    if action == "query-attachments":
        rows = wsdb.query(f"SELECT ID, post_title, guid, post_mime_type FROM {p}posts WHERE post_type = 'attachment' ORDER BY ID DESC LIMIT 50")
        return 200, {"success": True, "data": rows}

    if action == "toggle-plugin":
        slug = str(data.get("plugin", "")).strip()
        enable = str(data.get("enable", "1")) in ("1", "true", "True")
        if not slug:
            return 400, {"success": False, "data": {"message": "Missing plugin slug."}}
        toggle_plugin(slug, enable)
        return 200, {"success": True, "data": {"plugin": slug, "active": enable}}

    if action == "get-revisions":
        pid_raw = str(data.get("post_ID", ""))
        revs = get_post_revisions(int(pid_raw)) if pid_raw.isdigit() else []
        return 200, {"success": True, "data": revs}

    if action == "save-widget-order":
        update_option("ws_widgets_order", data.get("order", []))
        return 200, {"success": True, "data": {"saved": True}}

    if action == "sample-permalink":
        title = str(data.get("new_title", "")).strip() or "post"
        return 200, {"success": True, "data": {"slug": slugify(title)}}

    # Allow plugins hooked to `ws_ajax_<action>` or `wp_ajax_<action>`
    res_ws = do_action(f"ws_ajax_{action}", data, current_user)
    res_wp = do_action(f"wp_ajax_{action}", data, current_user)
    hook_res = res_ws or res_wp
    if hook_res:
        return 200, {"success": True, "data": hook_res[-1]}

    return 400, {"success": False, "data": {"message": f"Unknown AJAX action: {action}"}}
