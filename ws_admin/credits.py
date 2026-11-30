"""
Workshop Credits Screen (`ws_admin/credits.py`).
Python equivalent of `wp-admin/credits.php`.
"""

from typing import Any
import ws_config
from ws_admin.templates import render_admin_shell


def handle_credits(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Workshop {ws_config.WS_VERSION} Credits</h1></div>
    <div class="ws-tabs">
      <a href="/ws-admin/about" class="ws-tab">About</a>
      <a href="/ws-admin/credits" class="ws-tab is-active">Credits</a>
      <a href="/ws-admin/freedoms" class="ws-tab">Freedoms</a>
      <a href="/ws-admin/privacy" class="ws-tab">Privacy</a>
      <a href="/ws-admin/contribute" class="ws-tab">Contribute</a>
    </div>
    <div class="ws-card" style="max-width:820px;">
      <h3 class="ws-card-title">Workshop Core &amp; Open-Source Community</h3>
      <p>Workshop CMS is built in Python with open-source craftsmanship, combining Django-style architecture with full WordPress Theme (FSE &amp; Classic) and Plugin compatibility.</p>
      <p class="ws-muted">Licensed under the GNU General Public License v2.0 or later.</p>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Credits", "dashboard", body, current_user, active_submenu="about"), {}
