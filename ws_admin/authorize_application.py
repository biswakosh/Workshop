"""
Workshop Authorize Application Endpoint (`ws_admin/authorize_application.py`).
Python equivalent of `wp-admin/authorize-application.php`.
Generates an Application Password for external REST API clients on user approval.
"""

from typing import Any
from urllib.parse import urlencode

from ws_admin.templates import render_admin_shell
from ws_includes.auth import create_application_password
from ws_includes.formatting import esc_attr, esc_html


def handle_authorize_application(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    app_name = str(form.get("app_name") or query.get("app_name") or "External Application").strip()
    success_url = str(form.get("success_url") or query.get("success_url") or "").strip()
    reject_url = str(form.get("reject_url") or query.get("reject_url") or "/ws-admin/profile").strip()
    generated_pw = ""
    notice = ""

    if method == "POST":
        if form.get("reject"):
            return 302, "text/html", "", {"Location": reject_url}
        _, generated_pw = create_application_password(current_user["ID"], app_name)
        if success_url:
            sep = "&" if "?" in success_url else "?"
            qs = urlencode({"site_url": "http://localhost:3000", "user_login": current_user["user_login"], "password": generated_pw})
            return 302, "text/html", "", {"Location": f"{success_url}{sep}{qs}"}
        notice = f"Application password generated for '{app_name}'."

    if generated_pw:
        body = f"""
        <div class="ws-page-header"><h1 class="ws-page-title">Application Authorized</h1></div>
        <div class="ws-card" style="max-width:560px;">
          <p>Your new application password for <strong>{esc_html(app_name)}</strong> is:</p>
          <pre class="mono" style="background:#f8fafc;border:1px solid #e2e8f0;padding:12px;border-radius:6px;font-size:15px;">{esc_html(generated_pw)}</pre>
          <p class="ws-muted">Store this token securely. You can revoke it anytime from your Profile.</p>
          <a href="/ws-admin/profile" class="ws-btn ws-btn-primary">Go to Profile</a>
        </div>
        """
    else:
        body = f"""
        <div class="ws-page-header"><h1 class="ws-page-title">Authorize Application</h1></div>
        <div class="ws-card" style="max-width:560px;">
          <p>An external application wants to connect to your Workshop account as <strong>{esc_html(current_user['user_login'])}</strong>.</p>
          <form method="post" action="/ws-admin/authorize-application">
            <input type="hidden" name="success_url" value="{esc_attr(success_url)}" />
            <input type="hidden" name="reject_url" value="{esc_attr(reject_url)}" />
            <div class="ws-field">
              <label class="ws-label">Application Name</label>
              <input class="ws-input" type="text" name="app_name" value="{esc_attr(app_name)}" required />
            </div>
            <div style="display:flex;gap:10px;">
              <button type="submit" name="approve" value="1" class="ws-btn ws-btn-primary">Yes, I approve of this connection</button>
              <button type="submit" name="reject" value="1" class="ws-btn">No, I do not approve</button>
            </div>
          </form>
        </div>
        """
    return 200, "text/html; charset=utf-8", render_admin_shell("Authorize Application", "users", body, current_user, notice=notice), {}
