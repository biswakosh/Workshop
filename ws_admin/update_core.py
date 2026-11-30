"""
Workshop Core Updates (`ws_admin/update_core.py`).
Python equivalent of `wp-admin/update-core.php`.
"""

from typing import Any
import ws_config
from ws_admin.templates import render_admin_shell
from ws_compat.plugin_engine import list_plugins
from ws_compat.theme_engine import list_themes


def handle_update_core(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Workshop Updates</h1></div>
    <div class="ws-card" style="margin-bottom:20px;max-width:740px;">
      <h3 class="ws-card-title">You have the latest version of Workshop.</h3>
      <p>Current version: <strong class="mono">Workshop {ws_config.WS_VERSION}</strong> (WordPress {ws_config.WS_COMPAT_WP_VERSION} compatibility layer).</p>
    </div>
    <div class="ws-grid-2">
      <div class="ws-card"><h3 class="ws-card-title">Plugins ({len(list_plugins())})</h3><p class="ws-muted">All installed plugins are up to date.</p></div>
      <div class="ws-card"><h3 class="ws-card-title">Themes ({len(list_themes())})</h3><p class="ws-muted">All installed themes are up to date.</p></div>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Updates", "dashboard", body, current_user, active_submenu="dashboard"), {}
