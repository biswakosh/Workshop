"""
Workshop Setup Config Wizard (`ws_admin/setup_config.py`).
Python equivalent of `wp-admin/setup-config.php`.
"""

from typing import Any
import ws_config
from ws_admin.templates import render_admin_shell


def handle_setup_config(current_user: dict[str, Any] | None = None) -> tuple[int, str, str, dict[str, str]]:
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Workshop Configuration</h1></div>
    <div class="ws-card" style="max-width:620px;">
      <h3 class="ws-card-title">Active Configuration (<code>ws_config.py</code>)</h3>
      <p>Your <code>ws_config.py</code> file is already present and connected to SQLite at <span class="mono">{ws_config.WS_DB_PATH}</span>.</p>
      <p class="ws-muted">Table prefix: <span class="mono">{ws_config.WS_TABLE_PREFIX}</span></p>
    </div>
    """
    if current_user:
        return 200, "text/html; charset=utf-8", render_admin_shell("Setup Config", "settings", body, current_user), {}
    return 200, "text/html; charset=utf-8", f"<!DOCTYPE html><html><body style='font-family:system-ui,sans-serif;max-width:580px;margin:48px auto;'>{body}<p><a href='/ws-login'>Log In</a></p></body></html>", {}
