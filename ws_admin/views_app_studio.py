"""
Workshop Enterprise App Studio, Multi-Framework Runtime, Subdomain & Homepage Router,
and Multi-Platform OS Builder Admin Views (`ws_admin/views_app_studio.py`).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from urllib.parse import quote

from ws_admin.templates import render_admin_shell
from ws_compat.framework_bridge import (
    ENTERPRISE_BLUEPRINTS,
    ensure_demo_android_app,
    get_studio_routing,
    list_all_studio_domains,
    list_app_api_keys,
    list_collection_records,
    list_collections,
    list_mounted_apps,
    list_webhooks,
    read_app_service_log,
)
from ws_includes.db import get_option
from ws_includes.domain_manager import DOMAIN_REGISTRARS, generate_dns_setup_guide
from ws_includes.formatting import esc_attr, esc_html, esc_url


def _detect_node_version() -> str:
    node_bin = shutil.which("node")
    if not node_bin:
        return ""
    try:
        out = subprocess.run([node_bin, "-v"], capture_output=True, text=True, timeout=2)
        return (out.stdout or "").strip()
    except Exception:
        return "installed"


def view_app_studio(
    user: dict[str, Any],
    notice: str = "",
    error: str = "",
    query: dict[str, str] | None = None,
    build_output: str = "",
) -> str:
    from ws_includes.project_db import list_project_databases

    ensure_demo_android_app()
    apps = list_mounted_apps()
    routing = get_studio_routing()
    has_php_cli = bool(shutil.which("php"))
    node_ver = _detect_node_version()
    has_npm = bool(shutil.which("npm"))

    dbs_by_slug: dict[str, list[dict[str, Any]]] = {}
    for pdb in list_project_databases(scope_filter="studio"):
        pkey = str(pdb.get("project_key") or "")
        if pkey.startswith("studio:"):
            dbs_by_slug.setdefault(pkey[len("studio:"):], []).append(pdb)

    q = query or {}
    edit_slug = q.get("edit_env", "")
    dom_slug = q.get("edit_domains", "")
    log_slug = q.get("view_logs", "")
    db_slug = q.get("manage_db", "")

    active_count = sum(1 for a in apps if a["status"] == "active")
    running_count = sum(1 for a in apps if a.get("running"))
    demo_app = next((a for a in apps if a["slug"] == "demo-android"), None)

    if demo_app:
        demo_domains_str = ", ".join(demo_app["domains"] or [demo_app["primary_domain"]])
        demo_card = f"""
        <div class="ws-card" style="margin-bottom:20px;border-left:4px solid #0f766e;display:flex;justify-content:space-between;align-items:center;gap:18px;flex-wrap:wrap;">
          <div style="min-width:260px;flex:1;">
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:#0f766e;">Live Studio Demo · Android App on Subdomain</div>
            <h3 style="margin:4px 0 4px;font-size:17px;">{esc_html(demo_app['name'])}</h3>
            <p class="ws-muted" style="margin:0;font-size:13px;">
              Subdomain: <code class="mono">{esc_html(demo_domains_str)}</code> · Mount Path: <code class="mono">{esc_html(demo_app['mount_url'])}</code> · BaaS Collection: <code class="mono">mobile_tasks</code>
            </p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <a href="{esc_url(demo_app['preview_url'])}" target="_blank" class="ws-btn ws-btn-primary">Preview Subdomain ↗</a>
            <a href="{esc_url(demo_app['mount_url'])}" target="_blank" class="ws-btn ws-btn-dark">Open App Path ↗</a>
            <form method="post" action="/ws-admin/app-builder" style="margin:0;">
              <input type="hidden" name="target_os" value="android-apk" />
              <input type="hidden" name="app_name" value="{esc_attr(demo_app['name'])}" />
              <input type="hidden" name="bundle_id" value="org.workshop.demoandroid" />
              <input type="hidden" name="version" value="1.0.0" />
              <input type="hidden" name="collection_slug" value="mobile_tasks" />
              <input type="hidden" name="mounted_app_slug" value="demo-android" />
              <input type="hidden" name="accent_color" value="#0f766e" />
              <button type="submit" class="ws-btn">Export Android App</button>
            </form>
          </div>
        </div>
        """
    else:
        demo_card = """
        <div class="ws-card" style="margin-bottom:20px;border-left:4px solid #64748b;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;">
          <div>
            <h3 style="margin:0 0 4px;font-size:15px;">Demo Android App Not Mounted</h3>
            <p class="ws-muted" style="margin:0;">Install the working Demo Android WebApp + PWA bound to subdomain <code class="mono">android.workshop.local</code>.</p>
          </div>
          <a href="/ws-admin/app-studio?restore_demo=1" class="ws-btn ws-btn-primary">Install Demo Android App</a>
        </div>
        """

    # Homepage Redirect & Subdomain Routing Panel
    hp_app_opts = '<option value="">-- Select App --</option>' + "".join(
        f'<option value="{esc_attr(a["slug"])}" {"selected" if routing["homepage_app"] == a["slug"] else ""}>{esc_html(a["name"])} (/apps/{esc_html(a["slug"])}/)</option>'
        for a in apps
    )
    hp_modes = [
        ("none", "Off — Standard Workshop CMS Homepage"),
        ("serve", "Serve Selected App Directly on Homepage (/)"),
        ("redirect", "HTTP 302 Redirect Homepage (/) to App Path or Custom URL"),
        ("redirect_subdomain", "HTTP 302 Redirect Homepage (/) to App Subdomain Preview"),
    ]
    hp_mode_opts = "".join(
        f'<option value="{esc_attr(k)}" {"selected" if routing["homepage_action"] == k else ""}>{esc_html(lbl)}</option>'
        for k, lbl in hp_modes
    )
    if routing["homepage_action"] != "none" and routing["homepage_app"]:
        routing_status = f'Active: Homepage (/) is set to <strong>{esc_html(routing["homepage_action"])}</strong> &rarr; <code class="mono">{esc_html(routing["homepage_app"])}</code>'
    else:
        routing_status = "Default: Homepage (/) serves your Workshop CMS website cleanly while admin routes stay protected."

    routing_card = f"""
    <div class="ws-card" style="margin-bottom:20px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
        <div>
          <h3 class="ws-card-title" style="margin:0;">Homepage Redirect &amp; Subdomain Routing</h3>
          <p class="ws-muted" style="margin:4px 0 0;font-size:13px;">{routing_status}</p>
        </div>
        <span class="ws-muted mono" style="font-size:12px;">Wildcard Subdomain: *.{esc_html(routing['preview_base_domain'])} &amp; *.localhost</span>
      </div>
      <form method="post" action="/ws-admin/app-studio" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;align-items:end;">
        <input type="hidden" name="action" value="set_routing" />
        <div class="ws-field" style="margin:0;">
          <label class="ws-label">Homepage (/) Behavior</label>
          <select name="homepage_action" class="ws-select">{hp_mode_opts}</select>
        </div>
        <div class="ws-field" style="margin:0;">
          <label class="ws-label">Target Studio App</label>
          <select name="homepage_app" class="ws-select">{hp_app_opts}</select>
        </div>
        <div class="ws-field" style="margin:0;">
          <label class="ws-label">Custom Redirect URL (optional)</label>
          <input class="ws-input mono" type="text" name="custom_redirect_url" value="{esc_attr(routing['custom_redirect_url'])}" placeholder="e.g. https://app.example.com" />
        </div>
        <div class="ws-field" style="margin:0;">
          <label class="ws-label">Base Preview Domain</label>
          <input class="ws-input mono" type="text" name="preview_base_domain" value="{esc_attr(routing['preview_base_domain'])}" placeholder="workshop.local" />
        </div>
        <div>
          <button type="submit" class="ws-btn ws-btn-dark" style="width:100%;">Save Routing Rule</button>
        </div>
      </form>
    </div>
    """

    reg_opts = "".join(
        f'<option value="{esc_attr(rk)}">{esc_html(rv["label"])}</option>'
        for rk, rv in DOMAIN_REGISTRARS.items()
    )
    studio_app_opts = "".join(
        f'<option value="{esc_attr(a["slug"])}">{esc_html(a["name"])} (ws-content/apps/{esc_html(a["folder"])})</option>'
        for a in apps
    )
    domain_records = list_all_studio_domains()
    domain_rows = ""
    for rec in domain_records:
        reg_lbl = DOMAIN_REGISTRARS.get(rec["registrar"], DOMAIN_REGISTRARS["custom"])["label"]
        guide = generate_dns_setup_guide(rec["host"], rec["registrar"], rec["verify_token"])
        dns_rows_html = "".join(
            f'<tr><td class="mono">{esc_html(dr["type"])}</td><td class="mono">{esc_html(dr["host"])}</td><td class="mono" style="word-break:break-all;">{esc_html(dr["value"])}</td><td class="mono">{esc_html(dr["ttl"])}</td></tr>'
            for dr in guide["records"]
        )
        per_app_opts = "".join(
            f'<option value="{esc_attr(a["slug"])}" {"selected" if a["slug"] == rec["app_slug"] else ""}>{esc_html(a["folder"])}</option>'
            for a in apps
        )
        state_lbl = '<span style="color:#15803d;font-weight:600;">Active</span>' if rec["enabled"] else '<span style="color:#64748b;font-weight:600;">Paused</span>'
        toggle_lbl = "Pause" if rec["enabled"] else "Enable"
        domain_rows += f"""
        <tr>
          <td>
            <div><strong class="mono" style="font-size:13px;">{esc_html(rec['host'])}</strong></div>
            <div class="ws-muted" style="font-size:12px;">{esc_html('Subdomain' if rec['kind'] == 'subdomain' else 'External Domain')} · {esc_html(reg_lbl)} · {state_lbl}</div>
          </td>
          <td>
            <form method="post" action="/ws-admin/app-studio" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:0;">
              <input type="hidden" name="action" value="update_studio_domain_root" />
              <input type="hidden" name="bind_host" value="{esc_attr(rec['host'])}" />
              <select name="target_slug" class="ws-select mono" style="width:auto;min-width:145px;padding:4px 8px;font-size:12px;">{per_app_opts}</select>
              <input type="text" name="doc_root" value="{esc_attr(rec['doc_root'])}" class="ws-input mono" style="width:95px;padding:4px 8px;font-size:12px;" placeholder="/ (root)" title="Document root subfolder inside project (e.g. dist, public, build)" />
              <button type="submit" class="ws-btn ws-btn-sm">Update Root</button>
            </form>
            <div class="ws-muted mono" style="font-size:11.5px;margin-top:4px;">ws-content/apps/{esc_html(rec['folder'])}{('/' + esc_html(rec['doc_root'])) if rec['doc_root'] else ''}</div>
          </td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:6px;">
              <a href="{esc_url(rec['preview_url'])}" target="_blank" class="ws-btn ws-btn-sm ws-btn-dark">Preview ↗</a>
              <a href="/ws-admin/app-studio?verify_dns={esc_attr(rec['host'])}" class="ws-btn ws-btn-sm">Verify DNS</a>
              <form method="post" action="/ws-admin/app-studio" style="display:inline;margin:0;">
                <input type="hidden" name="action" value="toggle_studio_domain" />
                <input type="hidden" name="bind_host" value="{esc_attr(rec['host'])}" />
                <button type="submit" class="ws-btn ws-btn-sm">{toggle_lbl}</button>
              </form>
              <form method="post" action="/ws-admin/app-studio" style="display:inline;margin:0;">
                <input type="hidden" name="action" value="delete_studio_domain" />
                <input type="hidden" name="bind_host" value="{esc_attr(rec['host'])}" />
                <button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">Remove</button>
              </form>
            </div>
            <details style="font-size:12px;">
              <summary style="cursor:pointer;color:#0369a1;font-weight:600;">DNS Setup Instructions ({esc_html(reg_lbl)})</summary>
              <div style="margin-top:8px;padding:10px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;">
                <p class="ws-muted" style="margin:0 0 8px;font-size:12px;">{esc_html(guide['tip'])}</p>
                <table class="ws-table" style="font-size:11.5px;">
                  <thead><tr><th>Type</th><th>Host</th><th>Value</th><th>TTL</th></tr></thead>
                  <tbody>{dns_rows_html}</tbody>
                </table>
              </div>
            </details>
          </td>
        </tr>
        """
    if not domain_rows:
        domain_rows = '<tr><td colspan="3" class="ws-muted" style="text-align:center;padding:18px;">No Studio custom domains or subdomains bound yet. Connect one above.</td></tr>'

    studio_domain_card = f"""
    <div class="ws-card" style="margin-bottom:20px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
        <div>
          <h3 class="ws-card-title" style="margin:0;">External Domain Registrar Setup, Subdomains &amp; Document Root Manager</h3>
          <p class="ws-muted" style="margin:4px 0 0;font-size:13px;">Connect domains from Cloudflare, Namecheap, GoDaddy, Hostinger, Porkbun, AWS, or any DNS registrar and switch any domain&apos;s project folder or document root (<code class="mono">/dist</code>, <code class="mono">/public</code>) anytime.</p>
        </div>
      </div>
      <form method="post" action="/ws-admin/app-studio" style="padding-bottom:16px;margin-bottom:16px;border-bottom:1px solid #e2e8f0;">
        <input type="hidden" name="action" value="add_studio_domain" />
        <div class="ws-grid-3" style="margin-bottom:12px;">
          <div class="ws-field" style="margin:0;">
            <label class="ws-label">Target Studio Project Folder</label>
            <select name="target_slug" class="ws-select mono" required>{studio_app_opts}</select>
          </div>
          <div class="ws-field" style="margin:0;">
            <label class="ws-label">Domain Company / DNS Provider</label>
            <select name="registrar" class="ws-select">{reg_opts}</select>
          </div>
          <div class="ws-field" style="margin:0;">
            <label class="ws-label">Document Root Subfolder (optional)</label>
            <input type="text" name="doc_root" class="ws-input mono" placeholder="e.g. dist, public, build (blank = auto)" />
          </div>
        </div>
        <div class="ws-grid-3" style="align-items:end;">
          <div class="ws-field" style="margin:0;">
            <label class="ws-label">Connection Mode</label>
            <select id="ws_studio_bind_type" name="bind_type" class="ws-select" onchange="wsStudioToggleBind()">
              <option value="domain">External / Custom Domain (e.g. mybrand.com)</option>
              <option value="subdomain">Subdomain (e.g. api.mybrand.com)</option>
            </select>
          </div>
          <div id="ws_studio_domain_box" class="ws-field" style="margin:0;">
            <label class="ws-label">Custom Domain Hostname</label>
            <input type="text" name="custom_domain" class="ws-input mono" placeholder="app.yourdomain.com or yourdomain.com" />
          </div>
          <div id="ws_studio_sub_box" style="display:none;gap:8px;grid-template-columns:1fr 1fr;">
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Subdomain Prefix</label>
              <input type="text" name="subdomain_prefix" class="ws-input mono" placeholder="api, app" />
            </div>
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Parent Domain</label>
              <input type="text" name="base_domain" value="{esc_attr(routing['preview_base_domain'])}" class="ws-input mono" placeholder="yourdomain.com" />
            </div>
          </div>
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
            <label style="display:flex;align-items:center;gap:6px;font-size:12.5px;white-space:nowrap;">
              <input type="checkbox" name="include_www" value="1" /> + <code class="mono">www.</code>
            </label>
            <button type="submit" class="ws-btn ws-btn-primary" style="flex:1;white-space:nowrap;">Connect Domain / Subdomain</button>
          </div>
        </div>
      </form>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead><tr><th>Domain &amp; Registrar</th><th>Target Project Folder &amp; Document Root (Changeable)</th><th>DNS Guide &amp; Controls</th></tr></thead>
          <tbody>{domain_rows}</tbody>
        </table>
      </div>
      <script>
        function wsStudioToggleBind() {{
          var k = document.getElementById('ws_studio_bind_type').value;
          document.getElementById('ws_studio_domain_box').style.display = (k === 'domain') ? 'block' : 'none';
          document.getElementById('ws_studio_sub_box').style.display = (k === 'subdomain') ? 'grid' : 'none';
        }}
      </script>
    </div>
    """

    rows = ""
    for a in apps:
        fw_label = {
            "laravel": "Laravel MVC / Blade",
            "react": "React (Vite SPA)",
            "nodejs": "Node.js Server",
            "nodejs-spa": "Node / SPA",
            "python": "Python Microservice",
            "android-pwa": "Android App / PWA",
            "spa": "Static SPA",
        }.get(a["framework"], a["framework"].upper())
        is_active = a["status"] == "active"

        dom_tags = ", ".join(a["domains"]) if a["domains"] else f"{a['slug']}.{routing['preview_base_domain']} (auto)"
        hp_note = f' · <span style="color:#0284c7;font-weight:600;">Homepage: {esc_html(a["homepage_role"])}</span>' if a["homepage_role"] != "none" else ""
        doc_note = f"/{a['doc_root']}" if a.get("doc_root") else ""

        if a["running"]:
            proc_status = f'<div style="color:#15803d;font-size:12px;font-weight:600;">Process Running (:{a["proxy_port"]} · PID {a["pid"]})</div>'
        elif a["framework"] in ("laravel", "python", "react", "android-pwa", "spa"):
            proc_status = '<div class="ws-muted" style="font-size:12px;">Integrated Bridge / Static Ready</div>'
        else:
            proc_status = '<div class="ws-muted" style="font-size:12px;">Process Stopped</div>'

        proc_btns = ""
        if a["has_package_json"] or a["framework"] in ("react", "nodejs"):
            proc_btns += f"""
            <form method="post" action="/ws-admin/app-studio" style="margin:0;display:inline;">
              <input type="hidden" name="action" value="run_build" />
              <input type="hidden" name="slug" value="{esc_attr(a['slug'])}" />
              <input type="hidden" name="task_kind" value="{'npm_all' if a['framework'] == 'react' else 'npm_install'}" />
              <button type="submit" class="ws-btn ws-btn-sm">Build (npm)</button>
            </form>
            """
        if a["start_cmd"] or a["framework"] in ("nodejs", "react"):
            if a["running"]:
                proc_btns += f'<a href="/ws-admin/app-studio?stop={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm">Stop</a>'
            else:
                proc_btns += f'<a href="/ws-admin/app-studio?start={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm ws-btn-primary">Run Server</a>'

        app_dbs = dbs_by_slug.get(a["slug"], [])
        first_browsable = next((d for d in app_dbs if d.get("browsable")), None)
        if first_browsable:
            db_status_html = (
                f'<div style="font-size:12px;margin-top:3px;">'
                f'DB: <a href="/ws-admin/database?tab=projects&proj_db={quote(first_browsable["db_id"])}" style="color:#0369a1;font-weight:600;text-decoration:none;">'
                f'{esc_html(first_browsable["db_name"])} ({first_browsable["table_count"]} tbl) ↗</a></div>'
            )
            db_btn = f'<a href="/ws-admin/app-studio?manage_db={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm">DB ({len(app_dbs)})</a>'
        elif app_dbs:
            db_status_html = f'<div style="font-size:12px;color:#0369a1;font-weight:600;margin-top:3px;">DB: {esc_html(app_dbs[0]["engine"].upper())} (.env)</div>'
            db_btn = f'<a href="/ws-admin/app-studio?manage_db={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm">DB (Ext)</a>'
        else:
            db_status_html = f'<div class="ws-muted" style="font-size:11.5px;margin-top:3px;">DB: None · <a href="/ws-admin/app-studio?manage_db={esc_attr(a["slug"])}" style="color:#0284c7;">Create DB</a></div>'
            db_btn = f'<a href="/ws-admin/app-studio?manage_db={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm">+ Create DB</a>'

        toggle_btn = (
            f'<a href="/ws-admin/app-studio?pause={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm">Pause</a>'
            if is_active
            else f'<a href="/ws-admin/app-studio?publish={esc_attr(a["slug"])}" class="ws-btn ws-btn-sm ws-btn-primary">Publish</a>'
        )
        rows += f"""
        <tr>
          <td>
            <strong>{esc_html(a['name'])}</strong>
            <div class="ws-muted mono" style="font-size:12px;">{esc_html(a['mount_url'])} · Folder: ws-content/apps/{esc_html(a['folder'])}{esc_html(doc_note)}{hp_note}</div>
            <div class="ws-muted" style="font-size:12px;">Domains: <code class="mono">{esc_html(dom_tags)}</code></div>
          </td>
          <td>
            <code class="mono" style="font-size:12px;background:#f1f5f9;padding:3px 8px;border-radius:4px;">{esc_html(fw_label)}</code>
            <div style="margin-top:4px;">{'<span style="color:#15803d;font-weight:600;font-size:12.5px;">Published</span>' if is_active else '<span style="color:#64748b;font-size:12.5px;">Paused</span>'}</div>
            {proc_status}
            {db_status_html}
          </td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <a href="{esc_url(a['mount_url'])}" target="_blank" class="ws-btn ws-btn-sm ws-btn-dark">Launch ↗</a>
              <a href="{esc_url(a['preview_url'])}" target="_blank" class="ws-btn ws-btn-sm">Domain ↗</a>
              {proc_btns}
              <a href="/ws-admin/app-studio?edit_domains={esc_attr(a['slug'])}" class="ws-btn ws-btn-sm">Domains &amp; Root</a>
              {db_btn}
              <a href="/ws-admin/app-studio?edit_env={esc_attr(a['slug'])}" class="ws-btn ws-btn-sm">.env</a>
              <a href="/ws-admin/app-studio?view_logs={esc_attr(a['slug'])}" class="ws-btn ws-btn-sm">Logs</a>
              {toggle_btn}
              <a href="/ws-admin/app-studio?delete={esc_attr(a['slug'])}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a>
            </div>
          </td>
        </tr>
        """
    if not rows:
        rows = '<tr><td colspan="3" class="ws-muted" style="text-align:center;padding:24px;">No apps mounted yet. Create a Laravel, React, Node.js, Python, or Android app below.</td></tr>'

    # Contextual secondary panels (.env / Domains & Process / Logs)
    detail_panel = ""
    if edit_slug:
        target_app = next((x for x in apps if x["slug"] == edit_slug), None)
        if target_app:
            env_lines = "\n".join(f"{k}={v}" for k, v in target_app["env"].items())
            detail_panel += f"""
            <div class="ws-card" style="margin-top:20px;">
              <h3 class="ws-card-title">Environment Variables (.env) — {esc_html(target_app['name'])}</h3>
              <form method="post" action="/ws-admin/app-studio">
                <input type="hidden" name="action" value="save_env" />
                <input type="hidden" name="slug" value="{esc_attr(target_app['slug'])}" />
                <textarea name="env_text" rows="6" class="ws-textarea mono">{esc_html(env_lines)}</textarea>
                <div style="margin-top:10px;display:flex;gap:8px;">
                  <button type="submit" class="ws-btn ws-btn-primary">Save .env</button>
                  <a href="/ws-admin/app-studio" class="ws-btn">Close</a>
                </div>
              </form>
            </div>
            """

    if dom_slug:
        target_app = next((x for x in apps if x["slug"] == dom_slug), None)
        if target_app:
            detail_panel += f"""
            <div class="ws-card" style="margin-top:20px;">
              <h3 class="ws-card-title">Subdomains, Document Root &amp; Run Command — {esc_html(target_app['name'])}</h3>
              <form method="post" action="/ws-admin/app-studio" style="margin-bottom:16px;">
                <input type="hidden" name="action" value="save_domains" />
                <input type="hidden" name="slug" value="{esc_attr(target_app['slug'])}" />
                <div class="ws-grid-2">
                  <div class="ws-field">
                    <label class="ws-label">Subdomains / Custom Domains (comma or space separated)</label>
                    <input class="ws-input mono" type="text" name="domains_raw" value="{esc_attr(', '.join(target_app['domains']))}" placeholder="e.g. app.workshop.local, store.mybrand.com" />
                  </div>
                  <div class="ws-field">
                    <label class="ws-label">Default Document Root Subfolder</label>
                    <input class="ws-input mono" type="text" name="doc_root" value="{esc_attr(target_app.get('doc_root', ''))}" placeholder="blank = auto, or public, dist, build" />
                  </div>
                </div>
                <div class="ws-grid-2">
                  <div class="ws-field">
                    <label class="ws-label">Release Version</label>
                    <input class="ws-input mono" type="text" name="version" value="{esc_attr(target_app['version'])}" />
                  </div>
                  <div class="ws-field">
                    <label class="ws-label">Short Description</label>
                    <input class="ws-input" type="text" name="description" value="{esc_attr(target_app['description'])}" />
                  </div>
                </div>
                <div style="display:flex;gap:8px;">
                  <button type="submit" class="ws-btn ws-btn-primary">Save Domains &amp; Root</button>
                  <a href="/ws-admin/app-studio" class="ws-btn">Close</a>
                </div>
              </form>
              <form method="post" action="/ws-admin/app-studio" style="padding-top:14px;border-top:1px solid #e2e8f0;">
                <input type="hidden" name="action" value="start_custom" />
                <input type="hidden" name="slug" value="{esc_attr(target_app['slug'])}" />
                <label class="ws-label">Managed Server Start Command (node / npm / python3 / php)</label>
                <div style="display:flex;gap:8px;">
                  <input class="ws-input mono" type="text" name="start_cmd" value="{esc_attr(target_app['start_cmd'])}" placeholder="node server.js" />
                  <button type="submit" class="ws-btn ws-btn-dark">Start Process</button>
                </div>
              </form>
            </div>
            """

    if db_slug:
        target_app = next((x for x in apps if x["slug"] == db_slug), None)
        if target_app:
            app_dbs = dbs_by_slug.get(db_slug, [])
            adb_rows = ""
            for adb in app_dbs:
                sz = f"{round(adb['size_bytes'] / 1024, 1)} KB" if adb["size_bytes"] >= 1024 else (f"{adb['size_bytes']} B" if adb["browsable"] else "External")
                open_btn = f'<a href="/ws-admin/database?tab=projects&proj_db={quote(adb["db_id"])}" class="ws-btn ws-btn-sm ws-btn-primary">Open Tables &amp; SQL ↗</a>' if adb["browsable"] else ""
                exp_btn = f'<a href="/ws-admin/database?tab=projects&export_proj_db={quote(adb["db_id"])}" class="ws-btn ws-btn-sm">Export .SQL</a>' if adb["browsable"] else ""
                del_btn = (
                    f'<form method="post" action="/ws-admin/app-studio?manage_db={quote(db_slug)}" style="display:inline;margin:0;">'
                    f'<input type="hidden" name="action" value="delete_studio_db" />'
                    f'<input type="hidden" name="proj_db" value="{esc_attr(adb["db_id"])}" />'
                    f'<button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">Delete</button>'
                    f'</form>'
                ) if adb["browsable"] else ""
                adb_rows += f'<tr><td class="mono">{esc_html(adb["db_name"])}</td><td>{esc_html(adb["engine"].upper())}</td><td class="mono tabular-nums">{adb["table_count"] if adb["browsable"] else "—"}</td><td class="mono tabular-nums">{esc_html(sz)}</td><td><div style="display:flex;gap:6px;flex-wrap:wrap;">{open_btn}{exp_btn}{del_btn}</div></td></tr>'
            if not adb_rows:
                adb_rows = '<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:16px;">No database created for this app yet. Create a SQLite or External DB below.</td></tr>'
            detail_panel += f"""
            <div class="ws-card" style="margin-top:20px;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
                <h3 class="ws-card-title" style="margin:0;">Project Database Manager — {esc_html(target_app['name'])}</h3>
                <div style="display:flex;gap:8px;">
                  <a href="/ws-admin/database?tab=projects&target={quote('studio:' + db_slug)}" class="ws-btn ws-btn-sm">Full Project DB Studio ↗</a>
                  <a href="/ws-admin/app-studio" class="ws-btn ws-btn-sm">Close</a>
                </div>
              </div>
              <div class="ws-table-wrap" style="margin-bottom:16px;">
                <table class="ws-table">
                  <thead><tr><th>Database File / Connection</th><th>Engine</th><th>Tables</th><th>Size</th><th>Actions</th></tr></thead>
                  <tbody>{adb_rows}</tbody>
                </table>
              </div>
              <form method="post" action="/ws-admin/app-studio?manage_db={quote(db_slug)}" style="padding-top:12px;border-top:1px solid #e2e8f0;">
                <input type="hidden" name="action" value="provision_studio_db" />
                <input type="hidden" name="slug" value="{esc_attr(db_slug)}" />
                <div class="ws-grid-3" style="margin-bottom:10px;">
                  <div class="ws-field" style="margin:0;">
                    <label class="ws-label">Database Engine</label>
                    <select id="ws_studio_db_eng" name="db_engine" class="ws-select" onchange="wsToggleStudioDbEng()">
                      <option value="sqlite">Local SQLite (app.db)</option>
                      <option value="mysql">External MySQL</option>
                      <option value="postgresql">External PostgreSQL</option>
                      <option value="mariadb">External MariaDB</option>
                    </select>
                  </div>
                  <div id="ws_studio_db_sqlite_a" class="ws-field" style="margin:0;">
                    <label class="ws-label">SQLite Database Filename</label>
                    <input class="ws-input mono" type="text" name="db_filename" value="app.db" placeholder="app.db or data.sqlite" />
                  </div>
                  <div id="ws_studio_db_sqlite_b" class="ws-field" style="margin:0;">
                    <label class="ws-label">Starter Table Name (optional)</label>
                    <input class="ws-input mono" type="text" name="initial_table" value="app_items" placeholder="app_items" />
                  </div>
                </div>
                <div id="ws_studio_db_ext" style="display:none;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin-bottom:10px;">
                  <div class="ws-field" style="margin:0;"><label class="ws-label">Host</label><input class="ws-input mono" type="text" name="ext_host" value="127.0.0.1" /></div>
                  <div class="ws-field" style="margin:0;"><label class="ws-label">Port</label><input class="ws-input mono" type="text" name="ext_port" placeholder="3306 / 5432" /></div>
                  <div class="ws-field" style="margin:0;"><label class="ws-label">Database Name</label><input class="ws-input mono" type="text" name="ext_db_name" placeholder="app_prod" /></div>
                  <div class="ws-field" style="margin:0;"><label class="ws-label">Username</label><input class="ws-input mono" type="text" name="ext_user" placeholder="db_user" /></div>
                  <div class="ws-field" style="margin:0;"><label class="ws-label">Password</label><input class="ws-input mono" type="password" name="ext_password" /></div>
                </div>
                <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;">
                  <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm">+ Create &amp; Wire Database (.env)</button>
                  <label id="ws_studio_db_test_lbl" style="display:none;align-items:center;gap:6px;font-size:12.5px;">
                    <input type="checkbox" name="test_remote" value="1" /> Test live TCP connection before saving
                  </label>
                </div>
              </form>
              <script>
                function wsToggleStudioDbEng() {{
                  var e = document.getElementById('ws_studio_db_eng').value;
                  var isSql = (e === 'sqlite');
                  document.getElementById('ws_studio_db_sqlite_a').style.display = isSql ? 'block' : 'none';
                  document.getElementById('ws_studio_db_sqlite_b').style.display = isSql ? 'block' : 'none';
                  document.getElementById('ws_studio_db_ext').style.display = isSql ? 'none' : 'grid';
                  document.getElementById('ws_studio_db_test_lbl').style.display = isSql ? 'none' : 'flex';
                }}
              </script>
            </div>
            """

    if log_slug or build_output:
        log_text = build_output or read_app_service_log(log_slug)
        detail_panel += f"""
        <div class="ws-card" style="margin-top:20px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <h3 class="ws-card-title" style="margin:0;">Runtime &amp; Build Logs {f'— {esc_html(log_slug)}' if log_slug else ''}</h3>
            <a href="/ws-admin/app-studio" class="ws-btn ws-btn-sm">Close</a>
          </div>
          <pre class="mono" style="background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px;overflow:auto;max-height:320px;margin:0;font-size:12px;">{esc_html(log_text or 'No runtime log entries recorded yet.')}</pre>
        </div>
        """

    bp_cards = ""
    for bp_key, bp in ENTERPRISE_BLUEPRINTS.items():
        col = bp["collection"]
        bp_cards += f"""
        <div class="ws-card" style="display:flex;flex-direction:column;justify-content:space-between;gap:10px;">
          <div>
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#0284c7;letter-spacing:0.04em;">{esc_html(bp['framework'])} Blueprint</div>
            <h4 style="margin:4px 0 6px;font-size:14.5px;">{esc_html(bp['name'])}</h4>
            <p class="ws-muted" style="margin:0;font-size:12px;">Collection <code class="mono">{esc_html(col['slug'])}</code> + <code class="mono">/apps/{esc_html(bp['slug'])}/</code></p>
          </div>
          <form method="post" action="/ws-admin/app-studio" style="margin:0;">
            <input type="hidden" name="action" value="deploy_blueprint" />
            <input type="hidden" name="blueprint_key" value="{esc_attr(bp_key)}" />
            <button type="submit" class="ws-btn ws-btn-sm ws-btn-dark">1-Click Deploy</button>
          </form>
        </div>
        """

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Studio — Multi-Framework Runtime, Subdomains &amp; App Publishing</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Build, run, bind subdomains or Homepage (/), and publish Laravel, React, Node.js, Python &amp; Android apps from one workspace.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <a href="/ws-admin/database?tab=projects" class="ws-btn">Project DBs</a>
        <a href="/ws-admin/baas-models" class="ws-btn">BaaS Models</a>
        <a href="/ws-admin/api-keys" class="ws-btn">API Keys</a>
        <a href="/ws-admin/app-builder" class="ws-btn ws-btn-primary">Multi-OS &amp; APK Builder</a>
      </div>
    </div>

    <div class="ws-grid-4" style="margin-bottom:20px;">
      <div class="ws-card"><div class="ws-muted">Mounted &amp; Published</div><div class="tabular-nums" style="font-size:24px;font-weight:700;margin-top:4px;">{len(apps)} <span class="ws-muted" style="font-size:13px;font-weight:500;">({active_count} active)</span></div></div>
      <div class="ws-card"><div class="ws-muted">Live App Processes</div><div class="tabular-nums" style="font-size:24px;font-weight:700;margin-top:4px;">{running_count}</div></div>
      <div class="ws-card"><div class="ws-muted">Node.js / React Engine</div><div style="font-size:15px;font-weight:700;color:#15803d;margin-top:8px;">{esc_html(node_ver or 'Static Mode')}{' + npm' if has_npm else ''}</div></div>
      <div class="ws-card"><div class="ws-muted">Laravel &amp; Python Bridge</div><div style="font-size:15px;font-weight:700;color:#15803d;margin-top:8px;">Blade + Python Ready{' (+ PHP)' if has_php_cli else ''}</div></div>
    </div>

    {demo_card}
    {routing_card}
    {studio_domain_card}

    <div class="ws-card" style="margin-bottom:24px;padding:0;overflow:hidden;">
      <div style="padding:14px 18px;border-bottom:1px solid #e2e8f0;display:flex;justify-content:space-between;align-items:center;">
        <h3 class="ws-card-title" style="margin:0;">Mounted Applications, Folders &amp; Runtime Processes</h3>
        <span class="ws-muted" style="font-size:12.5px;">Each app runs inside its own folder under <code class="mono">ws-content/apps/</code></span>
      </div>
      <div class="ws-table-wrap" style="border:none;border-radius:0;">
        <table class="ws-table">
          <thead><tr><th>Application, Folder &amp; Domains</th><th>Framework &amp; Process</th><th>Controls</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
    </div>

    {detail_panel}

    <div class="ws-grid-2" style="align-items:start;margin-bottom:24px;">
      <div class="ws-card">
        <h3 class="ws-card-title">Create, Run &amp; Publish Project in Folder</h3>
        <form method="post" action="/ws-admin/app-studio">
          <input type="hidden" name="action" value="scaffold_app" />
          <div class="ws-grid-2">
            <div class="ws-field">
              <label class="ws-label">Project / App Name</label>
              <input class="ws-input" type="text" name="app_name" placeholder="e.g. Shop Frontend or Laravel CRM" required />
            </div>
            <div class="ws-field">
              <label class="ws-label">Isolated Folder Path (inside apps/)</label>
              <input class="ws-input mono" type="text" name="folder_path" placeholder="e.g. clients/shop or crm-api" />
            </div>
          </div>
          <div class="ws-grid-2">
            <div class="ws-field">
              <label class="ws-label">App Slug (/apps/&lt;slug&gt;/)</label>
              <input class="ws-input mono" type="text" name="app_slug" placeholder="optional — defaults to name" />
            </div>
            <div class="ws-field">
              <label class="ws-label">Document Root Subfolder</label>
              <input class="ws-input mono" type="text" name="doc_root" placeholder="optional: public, dist, build" />
            </div>
          </div>
          <div class="ws-grid-2">
            <div class="ws-field">
              <label class="ws-label">Framework Stack</label>
              <select name="framework" class="ws-select">
                <option value="laravel">Laravel MVC + Blade Bridge (routes/web.php, api.php)</option>
                <option value="react">React 18 + Vite JSX SPA (src/App.jsx + dist/)</option>
                <option value="nodejs">Node.js HTTP Server &amp; REST API (server.js process)</option>
                <option value="python">Python Web Microservice (app.py + Workshop DB)</option>
                <option value="android-pwa">Android Mobile WebApp / PWA (Material 3 + SW)</option>
              </select>
            </div>
            <div class="ws-field">
              <label class="ws-label">Domain Company / Registrar</label>
              <select name="registrar" class="ws-select">{reg_opts}</select>
            </div>
          </div>
          <div class="ws-field">
            <label class="ws-label">Bind Domain / Subdomain (optional)</label>
            <input class="ws-input mono" type="text" name="domains_raw" placeholder="e.g. shop.mybrand.com, api.workshop.local" />
          </div>
          <div style="padding:12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;margin-bottom:14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
              <label style="display:flex;align-items:center;gap:6px;font-weight:700;font-size:13px;">
                <input type="checkbox" name="auto_db" value="1" checked /> Create &amp; wire isolated Project Database on run
              </label>
            </div>
            <div class="ws-grid-3">
              <div class="ws-field" style="margin:0;">
                <label class="ws-label">Database Engine</label>
                <select id="ws_new_app_db_eng" name="db_engine" class="ws-select" onchange="wsToggleNewAppDb()">
                  <option value="sqlite">SQLite (app.db)</option>
                  <option value="mysql">External MySQL</option>
                  <option value="postgresql">External PostgreSQL</option>
                  <option value="mariadb">External MariaDB</option>
                  <option value="none">No Database</option>
                </select>
              </div>
              <div id="ws_new_app_db_sql_a" class="ws-field" style="margin:0;">
                <label class="ws-label">DB Filename</label>
                <input class="ws-input mono" type="text" name="db_filename" value="app.db" placeholder="app.db" />
              </div>
              <div id="ws_new_app_db_sql_b" class="ws-field" style="margin:0;">
                <label class="ws-label">Starter Table</label>
                <input class="ws-input mono" type="text" name="initial_table" value="app_items" placeholder="app_items" />
              </div>
            </div>
            <div id="ws_new_app_db_ext" style="display:none;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;margin-top:8px;">
              <input class="ws-input mono" type="text" name="ext_host" value="127.0.0.1" placeholder="Host" />
              <input class="ws-input mono" type="text" name="ext_port" placeholder="Port" />
              <input class="ws-input mono" type="text" name="ext_db_name" placeholder="Database Name" />
              <input class="ws-input mono" type="text" name="ext_user" placeholder="Username" />
              <input class="ws-input mono" type="password" name="ext_password" placeholder="Password" />
            </div>
          </div>
          <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:14px;font-size:13px;">
            <label style="display:flex;align-items:center;gap:6px;font-weight:600;">
              <input type="checkbox" name="auto_start" value="1" checked /> Start server process immediately (Node.js)
            </label>
            <label style="display:flex;align-items:center;gap:6px;font-weight:600;">
              <input type="checkbox" name="set_homepage" value="1" /> Set as Homepage (/)
            </label>
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">Create, Run &amp; Publish App</button>
          <script>
            function wsToggleNewAppDb() {{
              var v = document.getElementById('ws_new_app_db_eng').value;
              document.getElementById('ws_new_app_db_sql_a').style.display = (v === 'sqlite') ? 'block' : 'none';
              document.getElementById('ws_new_app_db_sql_b').style.display = (v === 'sqlite') ? 'block' : 'none';
              document.getElementById('ws_new_app_db_ext').style.display = (v === 'mysql' || v === 'postgresql' || v === 'mariadb') ? 'grid' : 'none';
            }}
          </script>
        </form>
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">Upload External Project (.zip)</h3>
        <p class="ws-muted" style="margin-top:0;">Upload any Laravel archive (<code>routes/web.php</code>, <code>resources/views</code>), React/Vite project (<code>package.json</code>), Node.js server (<code>server.js</code>), or Python bundle into its own folder.</p>
        <form method="post" action="/ws-admin/app-studio" enctype="multipart/form-data">
          <input type="hidden" name="action" value="upload_app_zip" />
          <div class="ws-grid-2">
            <div class="ws-field">
              <label class="ws-label">App Name (optional)</label>
              <input class="ws-input" type="text" name="app_name" placeholder="My Project" />
            </div>
            <div class="ws-field">
              <label class="ws-label">Target Folder Path (optional)</label>
              <input class="ws-input mono" type="text" name="folder_path" placeholder="e.g. clients/portal" />
            </div>
          </div>
          <div class="ws-grid-2">
            <div class="ws-field">
              <label class="ws-label">Domain / Subdomain (optional)</label>
              <input class="ws-input mono" type="text" name="domains_raw" placeholder="e.g. portal.mybrand.com" />
            </div>
            <div class="ws-field">
              <label class="ws-label">Document Root Subfolder</label>
              <input class="ws-input mono" type="text" name="doc_root" placeholder="e.g. dist, public" />
            </div>
          </div>
          <div class="ws-field">
            <input type="file" name="app_zip" accept=".zip" required />
          </div>
          <div style="display:flex;gap:14px;flex-wrap:wrap;margin-bottom:14px;font-size:13px;">
            <label style="display:flex;align-items:center;gap:6px;font-weight:600;">
              <input type="checkbox" name="auto_db" value="1" checked /> Auto-create SQLite DB (app.db) if none bundled
            </label>
            <label style="display:flex;align-items:center;gap:6px;font-weight:600;">
              <input type="checkbox" name="auto_start" value="1" /> Start server process immediately
            </label>
          </div>
          <button type="submit" class="ws-btn ws-btn-dark">Upload &amp; Publish ZIP</button>
        </form>
      </div>
    </div>

    <div>
      <h3 style="font-size:15px;margin:0 0 12px;">1-Click Enterprise Full-Stack Blueprints</h3>
      <div class="ws-grid-4">{bp_cards}</div>
    </div>
    """
    return render_admin_shell("Studio & Runtime", "app-studio", body, user, notice, error, active_submenu="app-studio")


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
        <p class="ws-muted" style="margin:4px 0 0;">Create custom database collections with automatic REST API CRUD endpoints at <code class="mono">/ws-json/app/v1/collections/&lt;slug&gt;</code>.</p>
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

    has_apk_sdk = bool(shutil.which("aapt") and shutil.which("apksigner"))

    app_opts = '<option value="">Main Site Frontend (/)</option>' + "".join(
        f'<option value="{esc_attr(a["slug"])}" {"selected" if a["slug"] == "demo-android" else ""}>{esc_html(a["name"])} (/apps/{esc_html(a["slug"])}/)</option>'
        for a in apps
    )
    col_opts = '<option value="posts">posts (Core CMS)</option><option value="pages">pages (Core CMS)</option>' + "".join(
        f'<option value="{esc_attr(c["slug"])}" {"selected" if c["slug"] == "mobile_tasks" else ""}>{esc_html(c["slug"])} (BaaS Collection)</option>'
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

    apk_note = (
        "Direct signed <code>.apk</code> compilation ready on host SDK."
        if has_apk_sdk
        else "Exports complete Android Studio Kotlin + Jetpack Compose + Gradle APK project + CI pipeline (host Android SDK not preinstalled)."
    )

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
            <input class="ws-input" type="text" name="app_name" value="Pulse Android Hub" required />
          </div>
          <div class="ws-field">
            <label class="ws-label">Company Bundle / Package ID</label>
            <input class="ws-input mono" type="text" name="bundle_id" value="org.workshop.demoandroid" required />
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
          <input type="color" name="accent_color" value="#0f766e" style="height:32px;width:48px;border:1px solid #cbd5e1;border-radius:5px;padding:2px;cursor:pointer;" />
          <span class="ws-muted">Automatically embeds your Workshop Shield Icon across all OS targets.</span>
        </div>
      </div>

      <div class="ws-card" style="margin-bottom:20px;border-left:4px solid #0284c7;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:16px;">
        <div>
          <h3 style="margin:0 0 4px;font-size:16px;">One-Click All-Platforms Enterprise Suite</h3>
          <p class="ws-muted" style="margin:0;">Generates Android Studio Kotlin, Flutter, iOS SwiftUI, Windows, macOS, Linux, Electron, PWA &amp; Laravel SDK inside one monorepo ZIP.</p>
        </div>
        <button type="submit" name="target_os" value="all-in-one" class="ws-btn ws-btn-primary">Build All Platforms (.zip)</button>
      </div>

      <div class="ws-grid-3" style="margin-bottom:24px;">
        <div class="ws-card">
          <h3 class="ws-card-title">Mobile Operating Systems</h3>
          <p class="ws-muted" style="margin-top:0;">{apk_note}</p>
          <div style="display:grid;gap:8px;">
            <button type="submit" name="target_os" value="android-apk" class="ws-btn ws-btn-primary">Download Android Package</button>
            <button type="submit" name="target_os" value="android" class="ws-btn ws-btn-dark">Android Studio Kotlin Suite (.zip)</button>
            <button type="submit" name="target_os" value="flutter" class="ws-btn">Flutter Project (.zip)</button>
            <button type="submit" name="target_os" value="ios" class="ws-btn">iPhone / iOS SwiftUI (.zip)</button>
          </div>
        </div>

        <div class="ws-card">
          <h3 class="ws-card-title">Desktop Operating Systems</h3>
          <p class="ws-muted" style="margin-top:0;">Desktop installers &amp; source bundles for Windows, macOS Universal &amp; Linux Debian/Ubuntu.</p>
          <div style="display:grid;gap:8px;">
            <button type="submit" name="target_os" value="windows" class="ws-btn ws-btn-primary">Windows Desktop Package (.zip)</button>
            <button type="submit" name="target_os" value="macos" class="ws-btn ws-btn-dark">macOS .app + .dmg Builder (.zip)</button>
            <button type="submit" name="target_os" value="linux" class="ws-btn ws-btn-dark">Linux Desktop + .deb Suite (.zip)</button>
          </div>
        </div>

        <div class="ws-card">
          <h3 class="ws-card-title">Web, Electron &amp; Framework SDKs</h3>
          <p class="ws-muted" style="margin-top:0;">Offline-ready installable PWA (works on Android, iOS &amp; Desktop), Electron &amp; Laravel SDK.</p>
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
