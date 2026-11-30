"""
Workshop Connectors Administration Screen (`ws_admin/options_connectors.py`).
Python equivalent of `wp-admin/options-connectors.php`.
Manages external service and AI connectors in `ws_options` (`ws_connectors`).
"""

from typing import Any

from ws_admin.admin import bootstrap_admin
from ws_admin.templates import render_admin_shell
from ws_includes.db import get_option, update_option
from ws_includes.formatting import esc_attr, esc_html

SCREEN_ROUTE = "/ws-admin/options-connectors"


def handle_options_connectors(
    method: str,
    form: dict[str, Any],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    notice = ""
    connectors = get_option(
        "ws_connectors",
        {
            "webhook_url": "",
            "search_provider": "internal",
            "media_cdn_url": "",
            "analytics_id": "",
            "enable_rest_bridge": "1",
        },
    )
    if not isinstance(connectors, dict):
        connectors = {}

    if method == "POST":
        connectors = {
            "webhook_url": str(form.get("webhook_url", "")).strip(),
            "search_provider": str(form.get("search_provider", "internal")).strip(),
            "media_cdn_url": str(form.get("media_cdn_url", "")).strip(),
            "analytics_id": str(form.get("analytics_id", "")).strip(),
            "enable_rest_bridge": "1" if form.get("enable_rest_bridge") else "0",
        }
        update_option("ws_connectors", connectors)
        notice = "Connectors configuration saved."

    sp = str(connectors.get("search_provider", "internal"))
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Connectors</h1></div>
    <div class="ws-tabs" style="flex-wrap:wrap;">
      <a href="/ws-admin/options-general" class="ws-tab">General</a>
      <a href="/ws-admin/options-writing" class="ws-tab">Writing</a>
      <a href="/ws-admin/options-reading" class="ws-tab">Reading</a>
      <a href="/ws-admin/options-discussion" class="ws-tab">Discussion</a>
      <a href="/ws-admin/options-media" class="ws-tab">Media</a>
      <a href="/ws-admin/options-permalink" class="ws-tab">Permalinks</a>
      <a href="/ws-admin/options-privacy" class="ws-tab">Privacy</a>
      <a href="/ws-admin/options-connectors" class="ws-tab is-active">Connectors</a>
    </div>
    <div class="ws-card" style="max-width:640px;">
      <h3 class="ws-card-title">External Service &amp; API Connectors</h3>
      <p class="ws-muted" style="margin-top:0;">Configure Workshop CMS external webhooks, CDN endpoints, search connectors, and REST bridge integrations.</p>
      <form method="post" action="/ws-admin/options-connectors">
        <div class="ws-field">
          <label class="ws-label">Publishing Webhook URL</label>
          <input class="ws-input mono" type="url" name="webhook_url" value="{esc_attr(str(connectors.get('webhook_url', '')))}" placeholder="https://example.org/hooks/workshop" />
        </div>
        <div class="ws-field">
          <label class="ws-label">Search Connector</label>
          <select name="search_provider" class="ws-select">
            <option value="internal" {'selected' if sp == 'internal' else ''}>Workshop Built-in SQLite Search</option>
            <option value="rest" {'selected' if sp == 'rest' else ''}>REST API Federated Search</option>
          </select>
        </div>
        <div class="ws-field">
          <label class="ws-label">Media CDN Base URL</label>
          <input class="ws-input mono" type="url" name="media_cdn_url" value="{esc_attr(str(connectors.get('media_cdn_url', '')))}" placeholder="https://cdn.example.org/ws-content/uploads" />
        </div>
        <div class="ws-field">
          <label class="ws-label">Analytics Measurement ID</label>
          <input class="ws-input mono" type="text" name="analytics_id" value="{esc_attr(str(connectors.get('analytics_id', '')))}" placeholder="WS-XXXX-1" />
        </div>
        <div class="ws-field">
          <label style="display:flex;align-items:center;gap:8px;">
            <input type="checkbox" name="enable_rest_bridge" value="1" {'checked' if str(connectors.get('enable_rest_bridge', '1')) == '1' else ''} />
            Enable Application Password &amp; REST Connector Bridge (<span class="mono">/ws-json/</span>)
          </label>
        </div>
        <button type="submit" class="ws-btn ws-btn-primary">Save Connectors</button>
      </form>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Connectors", "settings", body, current_user, notice=notice, active_submenu="connectors"), {}


def run_screen(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, dict[str, Any]],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    bootstrap_admin(SCREEN_ROUTE, current_user)
    return handle_options_connectors(method, form, current_user)
