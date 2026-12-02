"""
Workshop Admin Generic POST Handler (`ws_admin/admin_post.py`).
Python equivalent of `wp-admin/admin-post.php`.
Routes form submissions with `action` parameter to `admin_post_<action>` hooks.
"""

from typing import Any
from ws_includes.hooks import do_action


def dispatch_admin_post(
    query: dict[str, str],
    form: dict[str, Any],
    current_user: dict[str, Any] | None,
) -> tuple[int, str, str, dict[str, str]]:
    action = str(form.get("action") or query.get("action") or "").strip()
    if not action:
        return 400, "text/plain; charset=utf-8", "Missing action parameter.", {}
    prefix = "admin_post_" if current_user else "admin_post_nopriv_"
    results = do_action(f"{prefix}{action}", form, current_user)
    if not results:
        results = do_action(f"ws_post_{action}", form, current_user)
    if results and isinstance(results[-1], tuple) and len(results[-1]) == 4:
        return results[-1]
    return 302, "text/html; charset=utf-8", "", {"Location": "/ws-admin/?notice=Action+completed"}
