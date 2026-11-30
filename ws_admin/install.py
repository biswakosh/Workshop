"""
Workshop Installer & Upgrade (`ws_admin/install.py` and `ws_admin/upgrade.py`).
Python equivalent of `wp-admin/install.php`.
"""

from typing import Any
import ws_config
from ws_admin.templates import render_admin_shell
from ws_includes.db import get_option, init_schema, update_option
from ws_includes.formatting import esc_html


def handle_install(current_user: dict[str, Any] | None = None) -> tuple[int, str, str, dict[str, str]]:
    init_schema()
    site_title = str(get_option("blogname", "Workshop"))
    if current_user:
        body = f"""
        <div class="ws-page-header"><h1 class="ws-page-title">Workshop Already Installed</h1></div>
        <div class="ws-card" style="max-width:560px;">
          <p><strong>{esc_html(site_title)}</strong> is already installed and running Workshop <span class="mono">{ws_config.WS_VERSION}</span>.</p>
          <a href="/ws-admin/" class="ws-btn ws-btn-primary">Return to Dashboard</a>
        </div>
        """
        return 200, "text/html; charset=utf-8", render_admin_shell("Install", "dashboard", body, current_user), {}
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Install — Workshop</title></head>
    <body style="font-family:system-ui,sans-serif;max-width:540px;margin:60px auto;padding:20px;">
      <h1>Workshop {ws_config.WS_VERSION} Already Installed</h1>
      <p>You appear to have already installed Workshop. To reinstall please clear your database first.</p>
      <p><a href="/ws-login">Log In</a> · <a href="/">Visit {esc_html(site_title)}</a></p>
    </body></html>"""
    return 200, "text/html; charset=utf-8", html, {}


def handle_upgrade(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    init_schema()
    update_option("ws_db_version", ws_config.WS_VERSION)
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Database Upgrade Complete</h1></div>
    <div class="ws-card" style="max-width:560px;">
      <p>Your Workshop database has been verified and upgraded to schema version <strong class="mono">{ws_config.WS_VERSION}</strong>.</p>
      <a href="/ws-admin/" class="ws-btn ws-btn-primary">Continue to Dashboard</a>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Upgrade Workshop", "dashboard", body, current_user), {}
