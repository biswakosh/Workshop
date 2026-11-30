"""
Workshop Privacy Overview (`ws_admin/privacy.py`).
Python equivalent of `wp-admin/privacy.php`.
"""

from typing import Any
from ws_admin.templates import render_admin_shell


def handle_privacy(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    body = """
    <div class="ws-page-header"><h1 class="ws-page-title">Workshop Privacy Commitment</h1></div>
    <div class="ws-tabs">
      <a href="/ws-admin/about" class="ws-tab">About</a>
      <a href="/ws-admin/credits" class="ws-tab">Credits</a>
      <a href="/ws-admin/freedoms" class="ws-tab">Freedoms</a>
      <a href="/ws-admin/privacy" class="ws-tab is-active">Privacy</a>
      <a href="/ws-admin/contribute" class="ws-tab">Contribute</a>
    </div>
    <div class="ws-card" style="max-width:780px;">
      <p>Workshop runs locally on your server with SQLite storage and zero external telemetry. Configure your public Privacy Policy page under <a href="/ws-admin/options-privacy">Settings → Privacy</a> or inspect the <a href="/ws-admin/privacy-policy-guide">Policy Guide</a>.</p>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Privacy", "dashboard", body, current_user, active_submenu="about"), {}
