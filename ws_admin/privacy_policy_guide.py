"""
Workshop Privacy Policy Guide (`ws_admin/privacy_policy_guide.py`).
Python equivalent of `wp-admin/privacy-policy-guide.php`.
"""

from typing import Any
from ws_admin.templates import render_admin_shell


def handle_privacy_policy_guide(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    body = """
    <div class="ws-page-header">
      <h1 class="ws-page-title">Privacy Policy Guide</h1>
      <a href="/ws-admin/options-privacy" class="ws-btn">← Privacy Settings</a>
    </div>
    <div class="ws-card" style="max-width:820px;">
      <h3 class="ws-card-title">Suggested Privacy Policy Text</h3>
      <p><strong>Comments:</strong> When visitors leave comments on the site we collect the data shown in the comments form to assist spam detection.</p>
      <p><strong>Media:</strong> Uploaded images and files are stored under <code>ws-content/uploads/</code> and served publicly.</p>
      <p><strong>Cookies:</strong> Workshop sets an HttpOnly session cookie (<code>ws_auth_session</code>) when administrators or registered users sign in.</p>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Privacy Policy Guide", "settings", body, current_user, active_submenu="privacy"), {}
