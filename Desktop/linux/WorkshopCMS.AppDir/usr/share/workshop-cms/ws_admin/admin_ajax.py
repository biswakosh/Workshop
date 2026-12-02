"""
Workshop Admin AJAX Endpoint (`ws_admin/admin_ajax.py`).
Python equivalent of `wp-admin/admin-ajax.php`.
"""

import json
from typing import Any

from ws_admin.includes.ajax_actions import handle_ajax_action


def dispatch_admin_ajax(
    query: dict[str, str],
    form: dict[str, Any],
    json_body: dict[str, Any] | None,
    current_user: dict[str, Any] | None,
) -> tuple[int, str, str, dict[str, str]]:
    payload = dict(query)
    if form:
        payload.update(form)
    if json_body:
        payload.update(json_body)
    action = str(payload.get("action", "")).strip()
    if not action:
        return 400, "application/json; charset=utf-8", json.dumps({"success": False, "data": {"message": "Missing action parameter."}}), {}
    status, result = handle_ajax_action(action, payload, current_user)
    return status, "application/json; charset=utf-8", json.dumps(result), {"Cache-Control": "no-store"}
