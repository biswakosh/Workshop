"""
Workshop User Dashboard Controller (`ws_admin/user/admin.py`).
Python equivalent of `wp-admin/user/admin.php` & user dashboard screens.
"""

from typing import Any
from ws_admin.templates import render_admin_shell
from ws_includes.formatting import esc_html


def handle_user_admin_request(subpath: str, current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    clean = subpath.strip("/").replace(".php", "") or "index"
    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">User Dashboard ({esc_html(clean)})</h1>
      <a href="/ws-admin/profile" class="ws-btn ws-btn-primary">Edit My Profile</a>
    </div>
    <div class="ws-card" style="max-width:640px;">
      <h3 class="ws-card-title">Signed In Account</h3>
      <p><strong>{esc_html(current_user.get('display_name', 'Admin'))}</strong> (<span class="mono">{esc_html(current_user.get('user_login', 'admin'))}</span>)</p>
      <p class="ws-muted">Role: {esc_html(current_user.get('user_role', 'administrator'))} · Email: {esc_html(current_user.get('user_email', ''))}</p>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("User Admin", "users", body, current_user), {}
