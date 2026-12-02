"""
Workshop Freedoms Screen (`ws_admin/freedoms.py`).
Python equivalent of `wp-admin/freedoms.php`.
"""

from typing import Any
from ws_admin.templates import render_admin_shell


def handle_freedoms(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    body = """
    <div class="ws-page-header"><h1 class="ws-page-title">Your Four Software Freedoms</h1></div>
    <div class="ws-tabs">
      <a href="/ws-admin/about" class="ws-tab">About</a>
      <a href="/ws-admin/credits" class="ws-tab">Credits</a>
      <a href="/ws-admin/freedoms" class="ws-tab is-active">Freedoms</a>
      <a href="/ws-admin/privacy" class="ws-tab">Privacy</a>
      <a href="/ws-admin/contribute" class="ws-tab">Contribute</a>
    </div>
    <div class="ws-grid-2">
      <div class="ws-card"><h3 class="ws-card-title">0. Freedom to Run</h3><p>You have the freedom to run Workshop CMS for any purpose, personal or commercial.</p></div>
      <div class="ws-card"><h3 class="ws-card-title">1. Freedom to Study &amp; Modify</h3><p>You have access to the complete Python source code to study how Workshop works and adapt it.</p></div>
      <div class="ws-card"><h3 class="ws-card-title">2. Freedom to Redistribute</h3><p>You are free to share copies of Workshop with anyone under the GNU GPLv2+ license.</p></div>
      <div class="ws-card"><h3 class="ws-card-title">3. Freedom to Distribute Improvements</h3><p>You can publish your own themes, plugins, and forks of Workshop for the whole community.</p></div>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Freedoms", "dashboard", body, current_user, active_submenu="about"), {}
