"""
Workshop Enterprise App Studio, Multi-Framework Runtime, BaaS & Multi-Platform App Builder Admin Views (`ws_admin/views_app_studio.py`).
"""

import json
import shutil
from typing import Any

from ws_admin.templates import render_admin_shell
from ws_compat.framework_bridge import (
    ENTERPRISE_BLUEPRINTS,
    list_app_api_keys,
    list_collection_records,
    list_collections,
    list_mounted_apps,
    list_webhooks,
)
from ws_includes.db import get_option
from ws_includes.formatting import esc_attr, esc_html, esc_url


def view_app_studio(
    user: dict[str, Any],
    notice: str = "",
    error: str = "",
    query: dict[str, str] | None = None,
) -> str:
    apps = list_mounted_apps()
    has_php_cli = bool(shutil.which("php"))
    has_node = bool(shutil.which("node"))
    edit_slug = (query or {}).get("edit_env", "")

    rows = ""
    for a in apps:
        fw_label = {
            "laravel": "Laravel MVC / Blade Bridge",
            "python": "Python Microservice",
            "nodejs-spa": "Node / SPA Bundle",
            "spa": "Static / Headless SPA",
        }.get(a["framework"], a["framework"].upper())
        is_active = a["status"] == "active"
        toggle_btn = (
            f'<a href="/ws-admin/app-studio?pause={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm">Pause</a>'
            if is_active
            else f'<a href="/ws-admin/app-studio?activate={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm ws-btn-primary">Activate</a>'
        )
        rows += f"""
        <tr>
          <td>
            <strong>{esc_html(a['name'])}</strong>
            <div class="ws-muted mono">{esc_html(a['mount_url'])}</div>
          </td>
          <td><span class="mono" style="font-size:12px;background:#f1f5f9;padding:3px 8px;border-radius:5px;">{esc_html(fw_label)}</span></td>
          <td>{'<span style="color:#15803d;font-weight:600;">Active</span>' if is_active else '<span style="color:#64748b;">Paused</span>'}</td>
          <td style="display:flex;gap:6px;flex-wrap:wrap;">
            <a href="{esc_url(a['mount_url'])}" target="_blank" class="ws-btn ws-btn-sm ws-btn-dark">Launch ↗</a>
            {toggle_btn}
            <a href="/ws-admin/app-studio?edit_env={esc_attr(a['slug'])}" class="ws-btn ws-btn-sm">.env</a>
            <a href="/ws-admin/app-studio?delete={esc_attr(a['slug'])}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a>
          </td>
        </tr>
        """
    if not rows:
        rows = '<tr><td colspan="4" class="ws-muted" style="text-align:center;padding:24px;">No apps mounted yet. Deploy an Enterprise Blueprint below, create a Laravel/Python app, or upload a .zip project.</td></tr>'

    bp_cards = ""
    for bp_key, bp in ENTERPRISE_BLUEPRINTS.items():
        col = bp["collection"]
        bp_cards += f"""
        <div class="ws-card" style="display:flex;flex-direction:column;justify-content:space-between;gap:10px;">
          <div>
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#0284c7;letter-spacing:0.04em;">{esc_html(bp['framework'])} Blueprint</div>
            <h4 style="margin:4px 0 6px;font-size:15px;">{esc_html(bp['name'])}</h4>
            <p class="ws-muted" style="margin:0;font-size:12.5px;">Auto-creates collection <code class="mono">{esc_html(col['slug'])}</code> + mounted portal <code class="mono">/apps/{esc_html(bp['slug'])}/</code></p>
          </div>
          <form method="post" action="/ws-admin/app-studio" style="margin:0;">
            <input type="hidden" name="action" value="deploy_blueprint" />
            <input type="hidden" name="blueprint_key" value="{esc_attr(bp_key)}" />
            <button type="submit" class="ws-btn ws-btn-sm ws-btn-dark">1-Click Deploy</button>
          </form>
        </div>
        """

    env_panel = ""
    if edit_slug:
        target_app = next((x for x in apps if x["slug"] == edit_slug), None)
        if target_app:
            env_lines = "\n".join(f"{k}={v}" for k, v in target_app["env"].items())
            env_panel = f"""
            <div class="ws-card" style="margin-top:20px;">
              <h3 class="ws-card-title">Environment Variables (.env) — {esc_html(target_app['name'])}</h3>
              <form method="post" action="/ws-admin/app-studio">
                <input type="hidden" name="action" value="save_env" />
                <input type="hidden" name="slug" value="{esc_attr(target_app['slug'])}" />
                <textarea name="env_text" rows="6" class="ws-textarea mono">{esc_html(env_lines)}</textarea>
                <div style="margin-top:10px;display:flex;gap:8px;">
                  <button type="submit" class="ws-btn ws-btn-primary">Save .env</button>
                  <a href="/ws-admin/app-studio" class="ws-btn">Cancel</a>
                </div>
              </form>
            </div>
            """

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Enterprise App Studio &amp; Multi-Framework Runtime</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Host Laravel MVC/Blade apps, Python microservices, and frontend SPAs inside Workshop CMS while generating Android, iPhone, macOS, Windows &amp; Linux apps.</p>
      </div>
      <div style="display:flex;gap:8px;">
        <a href="/ws-admin/baas-models" class="ws-btn">Backend Data Models</a>
        <a href="/ws-admin/app-builder" class="ws-btn ws-btn-primary">Mobile, Desktop &amp; OS Builder</a>
      </div>
    </div>

    <div class="ws-grid-4" style="margin-bottom:20px;">
      <div class="ws-card"><div class="ws-muted">Mounted Apps</div><div class="tabular-nums" style="font-size:26px;font-weight:700;margin-top:4px;">{len(apps)}</div></div>
      <div class="ws-card"><div class="ws-muted">Python App Engine</div><div style="font-size:15px;font-weight:700;color:#15803d;margin-top:8px;">Active (Native)</div></div>
      <div class="ws-card"><div class="ws-muted">Laravel MVC Bridge</div><div style="font-size:15px;font-weight:700;color:#15803d;margin-top:8px;">Blade + Routes Ready{' (+ PHP CLI)' if has_php_cli else ''}</div></div>
      <div class="ws-card"><div class="ws-muted">Node / SPA Host</div><div style="font-size:15px;font-weight:700;color:#15803d;margin-top:8px;">{'Node + Static Ready' if has_node else 'Static SPA Ready'}</div></div>
    </div>

    <div style="margin-bottom:24px;">
      <h3 style="font-size:15px;margin:0 0 12px;">Enterprise Solution Blueprints (1-Click Full-Stack Provisioning)</h3>
      <div class="ws-grid-4">{bp_cards}</div>
    </div>

    <div class="ws-grid-2" style="align-items:start;">
      <div>
        <div class="ws-table-wrap">
          <table class="ws-table">
            <thead><tr><th>Application</th><th>Runtime</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>{rows}</tbody>
          </table>
        </div>
        {env_panel}
      </div>

      <div style="display:grid;gap:20px;">
        <div class="ws-card">
          <h3 class="ws-card-title">Create Custom Framework App</h3>
          <form method="post" action="/ws-admin/app-studio">
            <input type="hidden" name="action" value="scaffold_app" />
            <div class="ws-field">
              <label class="ws-label">Application Name</label>
              <input class="ws-input" type="text" name="app_name" placeholder="e.g. ERP Portal or Laravel CRM" required />
            </div>
            <div class="ws-field">
              <label class="ws-label">URL Slug (mounted at /apps/&lt;slug&gt;/)</label>
              <input class="ws-input mono" type="text" name="app_slug" placeholder="e.g. erp-portal" />
            </div>
            <div class="ws-field">
              <label class="ws-label">Framework Environment</label>
              <select name="framework" class="ws-select">
                <option value="laravel">Laravel MVC + Blade Bridge (routes/web.php, api.php, .blade.php)</option>
                <option value="python">Python Web Microservice (app.py + Workshop SQL DB)</option>
                <option value="spa">Headless Frontend SPA (HTML/JS + /ws-json/app/v1/)</option>
              </select>
            </div>
            <button type="submit" class="ws-btn ws-btn-primary">Create &amp; Mount App</button>
          </form>
        </div>

        <div class="ws-card">
          <h3 class="ws-card-title">Upload External Project (.zip)</h3>
          <p class="ws-muted" style="margin-top:0;">Upload any Laravel project archive (<code>routes/web.php</code>, <code>resources/views</code>), Python <code>app.py</code> bundle, or built SPA.</p>
          <form method="post" action="/ws-admin/app-studio" enctype="multipart/form-data">
            <input type="hidden" name="action" value="upload_app_zip" />
            <div class="ws-field">
              <label class="ws-label">App Name (optional)</label>
              <input class="ws-input" type="text" name="app_name" placeholder="My Uploaded App" />
            </div>
            <div class="ws-field">
              <input type="file" name="app_zip" accept=".zip" required />
            </div>
            <button type="submit" class="ws-btn ws-btn-dark">Upload &amp; Mount</button>
          </form>
        </div>
      </div>
    </div>
    """
    return render_admin_shell("App Studio & Runtime", "app-studio", body, user, notice, error, active_submenu="app-studio")


def view_baas_models(
    user: dict[str, Any],
    notice: str = "",
    error: str = "",
    query: dict[str, str] | None = None,
) -> str:
    cols = list_collections()
    selected_slug = (query or {}).get("collection", "")
    if not selected_slug and cols:
        selected_slug = cols[0]["slug"]

    col_rows = ""
    for c in cols:
        col_rows += f"""
        <tr>
          <td><strong>{esc_html(c['label'])}</strong><div class="mono ws-muted">{esc_html(c['slug'])}</div></td>
          <td class="mono" style="font-size:12px;">/ws-json/app/v1/collections/{esc_html(c['slug'])}</td>
          <td class="tabular-nums">{c['record_count']}</td>
          <td>{'Public Read' if c['public_read'] else 'API Key / Auth'}</td>
          <td style="display:flex;gap:6px;">
            <a href="/ws-admin/baas-models?collection={esc_attr(c['slug'])}" class="ws-btn ws-btn-sm">Browse</a>
            <a href="/ws-admin/baas-models?delete_col={esc_attr(c['slug'])}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a>
          </td>
        </tr>
        """
    if not col_rows:
        col_rows = '<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:20px;">No custom collections yet. Create one to expose instant REST CRUD endpoints.</td></tr>'

    records_panel = ""
    if selected_slug:
        recs = list_collection_records(selected_slug, limit=25)
        rec_rows = "".join(
            f"""
            <tr>
              <td class="tabular-nums">#{r['id']}</td>
              <td class="mono" style="font-size:12px;">{esc_html(json.dumps(r['data']))}</td>
              <td class="ws-muted">{esc_html(r['created_at'])}</td>
              <td><a href="/ws-admin/baas-models?collection={esc_attr(selected_slug)}&delete_rec={r['id']}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a></td>
            </tr>
            """
            for r in recs
        ) or '<tr><td colspan="4" class="ws-muted" style="text-align:center;padding:16px;">No records inserted yet.</td></tr>'

        records_panel = f"""
        <div class="ws-card" style="margin-top:20px;">
          <h3 class="ws-card-title">Records in <code>{esc_html(selected_slug)}</code></h3>
          <form method="post" action="/ws-admin/baas-models?collection={esc_attr(selected_slug)}" style="display:flex;gap:10px;margin-bottom:14px;flex-wrap:wrap;">
            <input type="hidden" name="action" value="insert_record" />
            <input type="hidden" name="collection_slug" value="{esc_attr(selected_slug)}" />
            <input class="ws-input mono" style="flex:1;min-width:260px;" type="text" name="record_json" placeholder='{{"title": "Sample Item", "price": 99}}' required />
            <button type="submit" class="ws-btn ws-btn-primary">Insert JSON Record</button>
          </form>
          <div class="ws-table-wrap">
            <table class="ws-table">
              <thead><tr><th>ID</th><th>JSON Payload</th><th>Created</th><th>Action</th></tr></thead>
              <tbody>{rec_rows}</tbody>
            </table>
          </div>
        </div>
        """

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Backend Data Models (Headless BaaS)</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Create custom SQLite data collections with automatic REST API CRUD endpoints at <code class="mono">/ws-json/app/v1/collections/&lt;slug&gt;</code>.</p>
      </div>
      <a href="/ws-json/app/v1/" target="_blank" class="ws-btn">Inspect Gateway JSON ↗</a>
    </div>

    <div class="ws-grid-2" style="align-items:start;">
      <div>
        <div class="ws-table-wrap">
          <table class="ws-table">
            <thead><tr><th>Collection</th><th>REST API Endpoint</th><th>Records</th><th>Access</th><th>Actions</th></tr></thead>
            <tbody>{col_rows}</tbody>
          </table>
        </div>
        {records_panel}
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">Create Data Model / Collection</h3>
        <form method="post" action="/ws-admin/baas-models">
          <input type="hidden" name="action" value="create_collection" />
          <div class="ws-field">
            <label class="ws-label">Model Label</label>
            <input class="ws-input" type="text" name="label" placeholder="e.g. Products or Invoices" required />
          </div>
          <div class="ws-field">
            <label class="ws-label">API Slug</label>
            <input class="ws-input mono" type="text" name="slug" placeholder="e.g. products" />
          </div>
          <div class="ws-field">
            <label class="ws-label">Fields (comma-separated)</label>
            <input class="ws-input mono" type="text" name="fields_csv" placeholder="name, price, sku, status" value="name, status" />
          </div>
          <div class="ws-field">
            <label style="display:flex;align-items:center;gap:8px;font-weight:600;">
              <input type="checkbox" name="public_read" value="1" /> Allow Public GET Reads (no API key needed for reading)
            </label>
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">Create Collection &amp; API</button>
        </form>
      </div>
    </div>
    """
    return render_admin_shell("Backend Data Models", "app-studio", body, user, notice, error, active_submenu="baas-models")


def view_app_builder(user: dict[str, Any], notice: str = "", error: str = "") -> str:
    site_url = str(get_option("siteurl", "http://localhost:3000"))
    apps = list_mounted_apps()
    cols = list_collections()
    history = get_option("ws_app_build_history", [])
    if not isinstance(history, list):
        history = []

    app_opts = '<option value="">Main Site Frontend (/)</option>' + "".join(
        f'<option value="{esc_attr(a["slug"])}">{esc_html(a["name"])} (/apps/{esc_html(a["slug"])}/)</option>'
        for a in apps
    )
    col_opts = '<option value="posts">posts (Core CMS)</option><option value="pages">pages (Core CMS)</option>' + "".join(
        f'<option value="{esc_attr(c["slug"])}">{esc_html(c["slug"])} (BaaS Collection)</option>'
        for c in cols
    )

    hist_rows = "".join(
        f'<tr>'
        f'<td><strong>{esc_html(h.get("name", ""))}</strong><div class="mono ws-muted" style="font-size:11.5px;">{esc_html(h.get("bundle_id", ""))} · v{esc_html(h.get("version", "1.0.0"))}</div></td>'
        f'<td class="mono">{esc_html(h.get("target", ""))}</td>'
        f'<td class="mono">{esc_html(h.get("filename", ""))}</td>'
        f'<td class="ws-muted">{esc_html(h.get("built_at", ""))}</td>'
        f'</tr>'
        for h in history
    ) or '<tr><td colspan="4" class="ws-muted" style="text-align:center;padding:16px;">No builds generated yet.</td></tr>'

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Enterprise Multi-OS Mobile &amp; Desktop Builder</h1>
        <p class="ws-muted" style="margin:4px 0 0;">One-click generation of Android, iPhone (iOS), macOS, Windows, Linux, Flutter, Electron, PWA &amp; Laravel SDK packages wired to your Workshop backend.</p>
      </div>
      <a href="/ws-admin/api-keys" class="ws-btn">Manage App API Keys</a>
    </div>

    <form method="post" action="/ws-admin/app-builder">
      <div class="ws-card" style="margin-bottom:20px;">
        <h3 class="ws-card-title">1. Enterprise Application Identity &amp; Backend Binding</h3>
        <div class="ws-grid-3">
          <div class="ws-field">
            <label class="ws-label">Software / App Name</label>
            <input class="ws-input" type="text" name="app_name" value="Workshop Enterprise" required />
          </div>
          <div class="ws-field">
            <label class="ws-label">Company Bundle / Package ID</label>
            <input class="ws-input mono" type="text" name="bundle_id" value="com.company.workshop" required />
          </div>
          <div class="ws-field">
            <label class="ws-label">Release Version</label>
            <input class="ws-input mono" type="text" name="version" value="1.0.0" required />
          </div>
          <div class="ws-field">
            <label class="ws-label">Workshop Backend Base URL</label>
            <input class="ws-input mono" type="url" name="backend_url" value="{esc_attr(site_url)}" required />
          </div>
          <div class="ws-field">
            <label class="ws-label">Target Data Collection (Live Sync)</label>
            <select name="collection_slug" class="ws-select">{col_opts}</select>
          </div>
          <div class="ws-field">
            <label class="ws-label">Embedded Web / App Portal</label>
            <select name="mounted_app_slug" class="ws-select">{app_opts}</select>
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding-top:4px;">
          <label class="ws-label" style="margin:0;">Brand Accent Color:</label>
          <input type="color" name="accent_color" value="#0284c7" style="height:32px;width:48px;border:1px solid #cbd5e1;border-radius:5px;padding:2px;cursor:pointer;" />
          <span class="ws-muted">Automatically embeds your Workshop Shield Icon across all OS targets.</span>
        </div>
      </div>

      <div class="ws-card" style="margin-bottom:20px;border-left:4px solid #0284c7;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:16px;">
        <div>
          <h3 style="margin:0 0 4px;font-size:16px;">One-Click All-Platforms Enterprise Suite (Compiled Binaries + Source)</h3>
          <p class="ws-muted" style="margin:0;">Includes ready-to-install signed Android <code>.apk</code>, Windows <code>.exe</code> &amp; Setup Installer, Linux <code>.deb</code> &amp; ELF, macOS <code>.dmg</code>, Flutter, iOS &amp; Laravel SDK inside <code>releases/</code>.</p>
        </div>
        <button type="submit" name="target_os" value="all-in-one" class="ws-btn ws-btn-primary">Build All Platforms + Binaries (.zip)</button>
      </div>

      <div class="ws-grid-3" style="margin-bottom:24px;">
        <div class="ws-card">
          <h3 class="ws-card-title">Mobile Operating Systems</h3>
          <p class="ws-muted" style="margin-top:0;">Direct signed Android <code>.apk</code> compiled on server, plus full Kotlin, Flutter &amp; SwiftUI Xcode projects.</p>
          <div style="display:grid;gap:8px;">
            <button type="submit" name="target_os" value="android-apk" class="ws-btn ws-btn-primary">Download Android App (.apk Direct)</button>
            <button type="submit" name="target_os" value="android" class="ws-btn ws-btn-dark">Android Studio + Signed APK (.zip)</button>
            <button type="submit" name="target_os" value="flutter" class="ws-btn">Flutter Project + Prebuilt APK (.zip)</button>
            <button type="submit" name="target_os" value="ios" class="ws-btn">iPhone / iOS SwiftUI + IPA CI (.zip)</button>
          </div>
        </div>

        <div class="ws-card">
          <h3 class="ws-card-title">Desktop Operating Systems</h3>
          <p class="ws-muted" style="margin-top:0;">Cross-compiled native 64-bit Windows <code>.exe</code>, NSIS Setup Installer, Linux <code>.deb</code> &amp; macOS <code>.dmg</code>.</p>
          <div style="display:grid;gap:8px;">
            <button type="submit" name="target_os" value="windows-exe" class="ws-btn ws-btn-primary">Download Windows App (.exe Direct)</button>
            <button type="submit" name="target_os" value="windows-installer" class="ws-btn ws-btn-dark">Download Windows Setup Installer (.exe)</button>
            <button type="submit" name="target_os" value="linux-deb" class="ws-btn ws-btn-dark">Download Linux Installer (.deb Direct)</button>
            <button type="submit" name="target_os" value="macos-dmg" class="ws-btn ws-btn-dark">Download macOS Disk Image (.dmg Direct)</button>
            <button type="submit" name="target_os" value="windows" class="ws-btn">Windows Full Package + .exe (.zip)</button>
            <button type="submit" name="target_os" value="macos" class="ws-btn">macOS .app + .dmg Bundle (.zip)</button>
            <button type="submit" name="target_os" value="linux" class="ws-btn">Linux ELF + .deb Bundle (.zip)</button>
          </div>
        </div>

        <div class="ws-card">
          <h3 class="ws-card-title">Web, Electron &amp; Framework SDKs</h3>
          <p class="ws-muted" style="margin-top:0;">Offline-ready installable PWA (works on iPhone Safari, Android &amp; Desktop), Electron &amp; Laravel SDK.</p>
          <div style="display:grid;gap:8px;">
            <button type="submit" name="target_os" value="pwa" class="ws-btn ws-btn-dark">Installable PWA (iOS / Android / Web)</button>
            <button type="submit" name="target_os" value="electron" class="ws-btn">Electron Multi-OS (Win / Mac / Linux)</button>
            <button type="submit" name="target_os" value="laravel-sdk" class="ws-btn">Laravel PHP Enterprise SDK</button>
          </div>
        </div>
      </div>
    </form>

    <div class="ws-card">
      <h3 class="ws-card-title">Enterprise Software Build History</h3>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead><tr><th>Application &amp; Bundle ID</th><th>Platform Target</th><th>Generated Package</th><th>Built At</th></tr></thead>
          <tbody>{hist_rows}</tbody>
        </table>
      </div>
    </div>
    """
    return render_admin_shell("Desktop & OS App Builder", "app-studio", body, user, notice, error, active_submenu="app-builder")


def view_api_keys(user: dict[str, Any], notice: str = "", error: str = "", new_key: str = "") -> str:
    keys = list_app_api_keys()
    hooks = list_webhooks()

    banner = ""
    if new_key:
        banner = f"""
        <div class="ws-card" style="margin-bottom:20px;background:#f0fdf4;border-color:#86efac;">
          <h3 style="margin:0 0 6px;color:#166534;">New API Key Created — Copy Now</h3>
          <p style="margin:0 0 8px;font-size:13px;color:#166534;">This key is stored as a SHA-256 hash and will not be shown again:</p>
          <code class="mono" style="display:block;padding:10px 12px;background:#ffffff;border:1px solid #bbf7d0;border-radius:6px;font-size:13.5px;user-select:all;">{esc_html(new_key)}</code>
        </div>
        """

    key_rows = "".join(
        f'<tr><td><strong>{esc_html(k["name"])}</strong></td><td class="mono">{esc_html(k["key_prefix"])}</td><td class="mono">{esc_html(k["scopes"])}</td><td class="ws-muted">{esc_html(k["last_used"] or "Never")}</td><td><a href="/ws-admin/api-keys?revoke={k["id"]}" class="ws-btn ws-btn-sm ws-btn-danger">Revoke</a></td></tr>'
        for k in keys
    ) or '<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:16px;">No App API keys created yet.</td></tr>'

    hook_rows = "".join(
        f'<tr><td class="mono">{esc_html(h["event_name"])}</td><td class="mono">{esc_html(h["target_url"])}</td><td><a href="/ws-admin/api-keys?del_hook={h["id"]}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a></td></tr>'
        for h in hooks
    ) or '<tr><td colspan="3" class="ws-muted" style="text-align:center;padding:16px;">No webhooks registered.</td></tr>'

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">API Keys &amp; Outbound Webhooks</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Authenticate desktop clients, Android/iPhone apps, and external Laravel servers via <code class="mono">X-Workshop-Key</code>.</p>
      </div>
    </div>
    {banner}
    <div class="ws-grid-2" style="align-items:start;">
      <div class="ws-card">
        <h3 class="ws-card-title">Scoped App API Keys</h3>
        <form method="post" action="/ws-admin/api-keys" style="display:flex;gap:8px;margin-bottom:16px;">
          <input type="hidden" name="action" value="create_key" />
          <input class="ws-input" type="text" name="key_name" placeholder="Client Name (e.g. Android Enterprise App)" required />
          <button type="submit" class="ws-btn ws-btn-primary">Generate Key</button>
        </form>
        <div class="ws-table-wrap">
          <table class="ws-table">
            <thead><tr><th>Name</th><th>Prefix</th><th>Scopes</th><th>Last Used</th><th>Action</th></tr></thead>
            <tbody>{key_rows}</tbody>
          </table>
        </div>
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">Outbound Webhooks</h3>
        <form method="post" action="/ws-admin/api-keys" style="margin-bottom:16px;">
          <input type="hidden" name="action" value="add_webhook" />
          <div class="ws-field">
            <label class="ws-label">Event</label>
            <select name="event_name" class="ws-select">
              <option value="collection.record.created">collection.record.created</option>
              <option value="*">All Backend Events (*)</option>
            </select>
          </div>
          <div class="ws-field">
            <label class="ws-label">Public Target HTTPS URL</label>
            <input class="ws-input mono" type="url" name="target_url" placeholder="https://example.com/webhooks/workshop" required />
          </div>
          <button type="submit" class="ws-btn ws-btn-dark">Register Webhook</button>
        </form>
        <div class="ws-table-wrap">
          <table class="ws-table">
            <thead><tr><th>Event</th><th>Target URL</th><th>Action</th></tr></thead>
            <tbody>{hook_rows}</tbody>
          </table>
        </div>
      </div>
    </div>
    """
    return render_admin_shell("API Keys & Webhooks", "app-studio", body, user, notice, error, active_submenu="api-keys")
