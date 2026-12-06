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

from ws_admin.icons import registrar_icon, tech_icon, ui_icon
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


def studio_subnav_tabs(active_key: str) -> str:
    """Shared navigation tabs across all 5 Studio sub-category pages."""
    items = [
        ("ai-studio", "AI Studio (Offline)", "/ws-admin/ai-studio", "studio"),
        ("app-studio", "Apps & Runtime", "/ws-admin/app-studio", "play"),
        ("baas-models", "Backend Data Models", "/ws-admin/baas-models", "layers"),
        ("project-dbs", "Project Databases", "/ws-admin/database?tab=projects&ctx=studio", "database"),
        ("app-builder", "Multi-OS & APK Builder", "/ws-admin/app-builder", "box"),
        ("api-keys", "API Keys & Webhooks", "/ws-admin/api-keys", "key"),
    ]
    links = "".join(
        f'<a href="{esc_url(href)}" class="ws-tab{" is-active" if key == active_key else ""}">'
        f'{ui_icon(icon_name, 14)} {esc_html(label)}</a>'
        for key, label, href, icon_name in items
    )
    return f'<div class="ws-tabs" style="margin-bottom:20px;">{links}</div>'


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
    verify_dns_host = q.get("verify_dns", "")
    requested_panel = q.get("panel", "")
    if verify_dns_host and not requested_panel:
        requested_panel = "domains"
    if requested_panel not in ("create", "upload", "domains", "routing", "blueprints"):
        requested_panel = "create"

    active_count = sum(1 for a in apps if a["status"] == "active")
    running_count = sum(1 for a in apps if a.get("running"))
    demo_app = next((a for a in apps if a["slug"] == "demo-android"), None)

    if demo_app:
        demo_domains_str = ", ".join(demo_app["domains"] or [demo_app["primary_domain"]])
        demo_card = f"""
        <div class="ws-card" style="margin-bottom:20px;border-color:#bae6fd;background:linear-gradient(135deg,#ffffff 0%,#f0fdfa 100%);display:flex;justify-content:space-between;align-items:center;gap:18px;flex-wrap:wrap;padding:16px 20px;">
          <div style="display:flex;align-items:center;gap:14px;min-width:260px;flex:1;">
            {tech_icon('android-pwa', 38)}
            <div>
              <div style="display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:#0f766e;">
                {ui_icon('activity', 13, '#0f766e')} Live Studio Demo · Android App on Subdomain
              </div>
              <h3 style="margin:3px 0 4px;font-size:16px;">{esc_html(demo_app['name'])}</h3>
              <p class="ws-muted" style="margin:0;font-size:12.5px;">
                Subdomain: <code class="mono">{esc_html(demo_domains_str)}</code> · Mount Path: <code class="mono">{esc_html(demo_app['mount_url'])}</code> · BaaS: <code class="mono">mobile_tasks</code>
              </p>
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <a href="{esc_url(demo_app['preview_url'])}" target="_blank" class="ws-btn ws-btn-primary ws-btn-sm">{ui_icon('globe', 13)} Preview Subdomain</a>
            <a href="{esc_url(demo_app['mount_url'])}" target="_blank" class="ws-btn ws-btn-dark ws-btn-sm">{ui_icon('external', 13)} Open App</a>
            <form method="post" action="/ws-admin/app-builder" style="margin:0;">
              <input type="hidden" name="target_os" value="android-apk" />
              <input type="hidden" name="app_name" value="{esc_attr(demo_app['name'])}" />
              <input type="hidden" name="bundle_id" value="org.workshop.demoandroid" />
              <input type="hidden" name="version" value="1.0.0" />
              <input type="hidden" name="collection_slug" value="mobile_tasks" />
              <input type="hidden" name="mounted_app_slug" value="demo-android" />
              <input type="hidden" name="accent_color" value="#0f766e" />
              <button type="submit" class="ws-btn ws-btn-sm">{ui_icon('download', 13)} Export Android App</button>
            </form>
          </div>
        </div>
        """
    else:
        demo_card = f"""
        <div class="ws-card" style="margin-bottom:20px;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;padding:16px 20px;">
          <div style="display:flex;align-items:center;gap:12px;">
            {tech_icon('android-pwa', 36)}
            <div>
              <h3 style="margin:0 0 4px;font-size:15px;">Demo Android App Not Mounted</h3>
              <p class="ws-muted" style="margin:0;">Install the working Demo Android WebApp + PWA bound to subdomain <code class="mono">android.workshop.local</code>.</p>
            </div>
          </div>
          <a href="/ws-admin/app-studio?restore_demo=1" class="ws-btn ws-btn-primary ws-btn-sm">{ui_icon('plus', 13)} Install Demo Android App</a>
        </div>
        """

    hp_app_opts = '<option value="">-- Select App --</option>' + "".join(
        f'<option value="{esc_attr(a["slug"])}" {"selected" if routing["homepage_app"] == a["slug"] else ""}>{esc_html(a["name"])} (/apps/{esc_html(a["slug"])}/)</option>'
        for a in apps
    )
    hp_modes = [
        ("none", "Off — Standard Workshop Homepage"),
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
        routing_status = "Default: Homepage (/) serves your Workshop website cleanly while admin routes stay protected."

    routing_panel_inner = f"""
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
      <div>
        <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('link', 16, '#0284c7')} Homepage Redirect &amp; Subdomain Routing</h3>
        <p class="ws-muted" style="margin:4px 0 0;font-size:13px;">{routing_status}</p>
      </div>
      <span class="ws-muted mono" style="font-size:12px;">Wildcard: *.{esc_html(routing['preview_base_domain'])} &amp; *.localhost</span>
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
        state_lbl = (
            f'<span class="ws-status-label ws-status-ok">{ui_icon("check", 12, "#15803d")} Active</span>'
            if rec["enabled"]
            else f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} Paused</span>'
        )
        toggle_lbl = "Pause" if rec["enabled"] else "Enable"
        domain_rows += f"""
        <tr>
          <td>
            <div style="display:flex;align-items:center;gap:8px;">
              {registrar_icon(rec['registrar'], 18)}
              <strong class="mono" style="font-size:13px;">{esc_html(rec['host'])}</strong>
            </div>
            <div class="ws-muted" style="font-size:12px;margin-top:3px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <span>{esc_html('Subdomain' if rec['kind'] == 'subdomain' else 'External Domain')} · {esc_html(reg_lbl)}</span>
              {state_lbl}
            </div>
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

    domains_panel_inner = f"""
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
      <div>
        <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('globe', 16, '#0284c7')} External Domain Registrar Setup, Subdomains &amp; Document Root Manager</h3>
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
    """

    domains_by_app: dict[str, list[dict[str, Any]]] = {}
    for drec in domain_records:
        domains_by_app.setdefault(str(drec.get("app_slug") or ""), []).append(drec)

    app_cards = ""
    for a in apps:
        fw_key = str(a["framework"] or "")
        fw_label = {
            "laravel": "Laravel MVC / Blade",
            "react": "React (Vite SPA)",
            "nodejs": "Node.js Server",
            "nodejs-spa": "Node / SPA",
            "python": "Python Microservice",
            "android-pwa": "Android App / PWA",
            "spa": "Static SPA",
        }.get(fw_key, fw_key.upper())
        filter_group = "nodejs" if fw_key in ("nodejs", "nodejs-spa") else ("react" if fw_key in ("react", "spa") else fw_key)
        is_active = a["status"] == "active"

        dom_tags = ", ".join(a["domains"]) if a["domains"] else f"{a['slug']}.{routing['preview_base_domain']}"
        hp_note = (
            f'<span class="ws-status-label ws-status-info">{ui_icon("globe", 12, "#0369a1")} Homepage: {esc_html(a["homepage_role"])}</span>'
            if a["homepage_role"] != "none"
            else ""
        )
        doc_note = f"/{a['doc_root']}" if a.get("doc_root") else ""

        if a["running"]:
            proc_status = f'<span class="ws-status-label ws-status-ok">{ui_icon("activity", 12, "#15803d")} Live (:{a["proxy_port"]})</span>'
        elif fw_key in ("laravel", "python", "react", "android-pwa", "spa"):
            proc_status = f'<span class="ws-status-label ws-status-info">{ui_icon("server", 12, "#0369a1")} Runtime Ready</span>'
        else:
            proc_status = f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} Stopped</span>'

        app_state_lbl = (
            f'<span class="ws-status-label ws-status-ok">{ui_icon("check", 12, "#15803d")} Published</span>'
            if is_active
            else f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} Paused</span>'
        )

        # Secondary actions inside clean dropdown menu so cards stay crisp and aligned
        dropdown_items = f'<a href="{esc_url(a["preview_url"])}" target="_blank" class="ws-action-item">{ui_icon("globe", 14, "#0284c7")} Preview Subdomain ↗</a>'
        if a["start_cmd"] or fw_key in ("nodejs", "react"):
            if a["running"]:
                dropdown_items += f'<a href="/ws-admin/app-studio?stop={esc_attr(a["slug"])}" class="ws-action-item">{ui_icon("stop", 14, "#b45309")} Stop Process</a>'
            else:
                dropdown_items += f'<a href="/ws-admin/app-studio?start={esc_attr(a["slug"])}" class="ws-action-item">{ui_icon("play", 14, "#15803d")} Start Process</a>'
        if a["has_package_json"] or fw_key in ("react", "nodejs"):
            task_kind = "npm_all" if fw_key == "react" else "npm_install"
            dropdown_items += f"""
            <form method="post" action="/ws-admin/app-studio" style="margin:0;">
              <input type="hidden" name="action" value="run_build" />
              <input type="hidden" name="slug" value="{esc_attr(a['slug'])}" />
              <input type="hidden" name="task_kind" value="{task_kind}" />
              <button type="submit" class="ws-action-item">{ui_icon('box', 14, '#475569')} Run Build (npm)</button>
            </form>
            """
        dropdown_items += (
            f'<a href="/ws-admin/app-studio?edit_domains={esc_attr(a["slug"])}" class="ws-action-item">{ui_icon("sliders", 14, "#475569")} Root &amp; DNS Settings</a>'
            f'<a href="/ws-admin/app-studio?edit_env={esc_attr(a["slug"])}" class="ws-action-item">{ui_icon("code", 14, "#475569")} Environment (.env)</a>'
            f'<a href="/ws-admin/app-studio?view_logs={esc_attr(a["slug"])}" class="ws-action-item">{ui_icon("terminal", 14, "#475569")} Runtime &amp; Build Logs</a>'
        )
        if is_active:
            dropdown_items += f'<a href="/ws-admin/app-studio?pause={esc_attr(a["slug"])}" class="ws-action-item">{ui_icon("pause", 14, "#b45309")} Pause App</a>'
        else:
            dropdown_items += f'<a href="/ws-admin/app-studio?publish={esc_attr(a["slug"])}" class="ws-action-item">{ui_icon("play", 14, "#15803d")} Publish App</a>'
        dropdown_items += f'<a href="/ws-admin/app-studio?delete={esc_attr(a["slug"])}" class="ws-action-item is-danger">{ui_icon("trash", 14, "#dc2626")} Delete App</a>'

        app_dbs = dbs_by_slug.get(a["slug"], [])
        first_browsable = next((d for d in app_dbs if d.get("browsable")), None)
        if first_browsable:
            db_summary_html = (
                f'<a href="/ws-admin/database?tab=projects&ctx=studio&proj_db={quote(first_browsable["db_id"])}" '
                f'style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 10px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:7px;text-decoration:none;color:#0f172a;font-size:12px;">'
                f'<span style="display:flex;align-items:center;gap:6px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">'
                f'{ui_icon("database", 14, "#0369a1")} <strong>{esc_html(first_browsable["db_name"])}</strong>'
                f'</span>'
                f'<span class="mono tabular-nums ws-muted" style="font-size:11px;white-space:nowrap;">{first_browsable["table_count"]} tables</span>'
                f'</a>'
            )
            db_btn_label = f'{ui_icon("database", 13)} Manage DB ({len(app_dbs)})'
        elif app_dbs:
            db_summary_html = (
                f'<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 10px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:7px;font-size:12px;">'
                f'<span style="display:flex;align-items:center;gap:6px;">{ui_icon("database", 14, "#0369a1")} <strong>{esc_html(app_dbs[0]["engine"].upper())}</strong> (.env)</span>'
                f'<span class="ws-muted" style="font-size:11px;">Connected</span>'
                f'</div>'
            )
            db_btn_label = f'{ui_icon("database", 13)} Manage DB'
        else:
            db_summary_html = (
                f'<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 10px;background:#f8fafc;border:1px dashed #cbd5e1;border-radius:7px;font-size:12px;">'
                f'<span style="display:flex;align-items:center;gap:6px;" class="ws-muted">{ui_icon("database", 14, "#64748b")} Auto-provision DB available</span>'
                f'<a href="/ws-admin/app-studio?manage_db={esc_attr(a["slug"])}" style="color:#0284c7;font-weight:600;text-decoration:none;white-space:nowrap;">+ Create</a>'
                f'</div>'
            )
            db_btn_label = f'{ui_icon("database", 13)} Manage DB'

        bound_doms = domains_by_app.get(a["slug"], [])
        if bound_doms:
            reg_items = "".join(
                f'<span style="display:inline-flex;align-items:center;gap:4px;font-size:11.5px;color:#334155;">'
                f'{registrar_icon(dr.get("registrar", "custom"), 14)} <span class="mono">{esc_html(dr["host"])}</span>'
                f'</span>'
                for dr in bound_doms[:2]
            )
            extra_cnt = f'<span class="ws-muted" style="font-size:11px;">+{len(bound_doms) - 2}</span>' if len(bound_doms) > 2 else ""
            registrar_strip = f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:6px 0;border-top:1px solid #f1f5f9;border-bottom:1px solid #f1f5f9;">{reg_items}{extra_cnt}</div>'
        else:
            registrar_strip = (
                f'<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 0;border-top:1px solid #f1f5f9;border-bottom:1px solid #f1f5f9;">'
                f'<span style="display:inline-flex;align-items:center;gap:6px;font-size:11.5px;color:#64748b;">'
                f'{registrar_icon("namecheap", 13)} {registrar_icon("cloudflare", 13)} {registrar_icon("godaddy", 13)} Domain / DNS Ready'
                f'</span>'
                f'<a href="/ws-admin/app-studio?edit_domains={esc_attr(a["slug"])}" style="font-size:11.5px;color:#0284c7;font-weight:600;text-decoration:none;">Bind DNS</a>'
                f'</div>'
            )

        search_blob = f"{a['name']} {a['slug']} {fw_label} {a['folder']} {dom_tags}".lower()
        app_cards += f"""
        <div class="ws-card ws-studio-app-card" data-fw="{esc_attr(filter_group)}" data-search="{esc_attr(search_blob)}" style="display:flex;flex-direction:column;justify-content:space-between;gap:12px;padding:16px;">
          <div>
            <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px;margin-bottom:8px;">
              <div style="display:flex;align-items:center;gap:10px;min-width:0;">
                {tech_icon(a['framework'], 36)}
                <div style="min-width:0;">
                  <div style="font-size:15px;font-weight:700;color:#0f172a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc_html(a['name'])}</div>
                  <div class="ws-muted" style="font-size:12px;">{esc_html(fw_label)}</div>
                </div>
              </div>
              <div style="display:flex;flex-direction:column;align-items:flex-end;gap:3px;flex-shrink:0;">
                {app_state_lbl}
                {proc_status}
              </div>
            </div>

            <div style="font-size:12px;color:#475569;margin-bottom:8px;">
              <div class="mono" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="{esc_attr(dom_tags)}">
                {esc_html(a['mount_url'])} · <span class="ws-muted">apps/{esc_html(a['folder'])}{esc_html(doc_note)}</span>
              </div>
              <div class="ws-muted mono" style="font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px;">
                {esc_html(dom_tags)}
              </div>
              {f'<div style="margin-top:4px;">{hp_note}</div>' if hp_note else ''}
            </div>

            {registrar_strip}
          </div>

          <div style="display:flex;flex-direction:column;gap:8px;">
            {db_summary_html}
            <div style="display:flex;align-items:center;gap:8px;padding-top:4px;">
              <a href="/ws-admin/app-studio?manage_db={esc_attr(a['slug'])}" class="ws-btn ws-btn-sm" style="flex:1;">{db_btn_label}</a>
              <a href="{esc_url(a['mount_url'])}" target="_blank" class="ws-btn ws-btn-sm ws-btn-dark" style="flex:1;">{ui_icon('external', 13)} Open App</a>
              <details class="ws-action-menu">
                <summary class="ws-btn ws-btn-sm" title="More App Controls" style="padding:5px 9px;">{ui_icon('sliders', 13)} ▾</summary>
                <div class="ws-action-dropdown">
                  {dropdown_items}
                </div>
              </details>
            </div>
          </div>
        </div>
        """
    if not app_cards:
        app_cards = '<div class="ws-card ws-muted" style="grid-column:1 / -1;text-align:center;padding:28px;">No apps mounted yet. Create a Laravel, React, Node.js, Python, or Android app in the workspace below.</div>'

    # Contextual secondary panels (.env / Domains & Process / Project DB / Logs)
    detail_panel = ""
    if edit_slug:
        target_app = next((x for x in apps if x["slug"] == edit_slug), None)
        if target_app:
            env_lines = "\n".join(f"{k}={v}" for k, v in target_app["env"].items())
            detail_panel += f"""
            <div class="ws-card" style="margin-bottom:20px;border-color:#cbd5e1;">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('code', 16, '#0284c7')} Environment Variables (.env) — {esc_html(target_app['name'])}</h3>
                <a href="/ws-admin/app-studio" class="ws-btn ws-btn-sm">Close</a>
              </div>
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

    if dom_slug:
        target_app = next((x for x in apps if x["slug"] == dom_slug), None)
        if target_app:
            detail_panel += f"""
            <div class="ws-card" style="margin-bottom:20px;border-color:#cbd5e1;">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('sliders', 16, '#0284c7')} Subdomains, Document Root &amp; Run Command — {esc_html(target_app['name'])}</h3>
                <a href="/ws-admin/app-studio" class="ws-btn ws-btn-sm">Close</a>
              </div>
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
                  <a href="/ws-admin/app-studio" class="ws-btn">Cancel</a>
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
                open_btn = f'<a href="/ws-admin/database?tab=projects&ctx=studio&proj_db={quote(adb["db_id"])}" class="ws-btn ws-btn-sm ws-btn-primary">Open Tables &amp; SQL ↗</a>' if adb["browsable"] else ""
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
            <div class="ws-card" style="margin-bottom:20px;border-color:#cbd5e1;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
                <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('database', 16, '#0284c7')} Project Database Manager — {esc_html(target_app['name'])}</h3>
                <div style="display:flex;gap:8px;">
                  <a href="/ws-admin/database?tab=projects&ctx=studio&target={quote('studio:' + db_slug)}" class="ws-btn ws-btn-sm">Full Project DB Studio ↗</a>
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
        <div class="ws-card" style="margin-bottom:20px;border-color:#cbd5e1;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('terminal', 16, '#0284c7')} Runtime &amp; Build Logs {f'— {esc_html(log_slug)}' if log_slug else ''}</h3>
            <a href="/ws-admin/app-studio" class="ws-btn ws-btn-sm">Close</a>
          </div>
          <pre class="mono" style="background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px;overflow:auto;max-height:320px;margin:0;font-size:12px;">{esc_html(log_text or 'No runtime log entries recorded yet.')}</pre>
        </div>
        """

    bp_cards = ""
    for bp_key, bp in ENTERPRISE_BLUEPRINTS.items():
        col = bp["collection"]
        bp_cards += f"""
        <div class="ws-card" style="display:flex;flex-direction:column;justify-content:space-between;gap:10px;padding:16px;">
          <div>
            <div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;">
              {tech_icon(bp['framework'], 28)}
              <div>
                <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#0284c7;letter-spacing:0.04em;">{esc_html(bp['framework'])} Blueprint</div>
                <h4 style="margin:2px 0 0;font-size:14px;">{esc_html(bp['name'])}</h4>
              </div>
            </div>
            <p class="ws-muted" style="margin:0;font-size:12px;">Collection <code class="mono">{esc_html(col['slug'])}</code> + <code class="mono">/apps/{esc_html(bp['slug'])}/</code></p>
          </div>
          <form method="post" action="/ws-admin/app-studio" style="margin:0;">
            <input type="hidden" name="action" value="deploy_blueprint" />
            <input type="hidden" name="blueprint_key" value="{esc_attr(bp_key)}" />
            <button type="submit" class="ws-btn ws-btn-sm ws-btn-dark" style="width:100%;">{ui_icon('plus', 13)} 1-Click Deploy</button>
          </form>
        </div>
        """

    panel_create_display = "block" if requested_panel == "create" else "none"
    panel_upload_display = "block" if requested_panel == "upload" else "none"
    panel_domains_display = "block" if requested_panel == "domains" else "none"
    panel_routing_display = "block" if requested_panel == "routing" else "none"
    panel_blueprints_display = "block" if requested_panel == "blueprints" else "none"

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">{ui_icon('studio', 22, '#0284c7')} App Studio &amp; Multi-Framework Runtime</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Build, run, bind subdomains or Homepage (/), and publish Laravel, React, Node.js, Python &amp; Android apps from one workspace.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="ws-btn ws-btn-primary" onclick="wsStudioSwitchPanel('create', true)">{ui_icon('plus', 14)} New Project</button>
        <a href="/ws-admin/app-builder" class="ws-btn ws-btn-dark">{ui_icon('box', 14)} Export Mobile / OS</a>
      </div>
    </div>

    {studio_subnav_tabs("app-studio")}

    <div class="ws-grid-4" style="margin-bottom:20px;">
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;gap:12px;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Mounted &amp; Published</div>
          <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{len(apps)} <span class="ws-muted" style="font-size:12.5px;font-weight:500;">({active_count} active)</span></div>
        </div>
        <div class="ws-icon-box" style="background:#eff6ff;color:#0284c7;">{ui_icon('studio', 20, '#0284c7')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;gap:12px;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Live App Processes</div>
          <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{running_count}</div>
        </div>
        <div class="ws-icon-box" style="background:#f0fdf4;color:#15803d;">{ui_icon('activity', 20, '#15803d')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;gap:12px;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Node.js / React Engine</div>
          <div style="font-size:14.5px;font-weight:700;color:#15803d;margin-top:6px;">{esc_html(node_ver or 'Static Mode')}{' + npm' if has_npm else ''}</div>
        </div>
        {tech_icon('react', 34)}
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;gap:12px;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Laravel &amp; Python Bridge</div>
          <div style="font-size:14.5px;font-weight:700;color:#15803d;margin-top:6px;">Blade + Python Ready{' (+ PHP)' if has_php_cli else ''}</div>
        </div>
        {tech_icon('laravel', 34)}
      </div>
    </div>

    <div style="margin-bottom:22px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:14px;">
        <div>
          <h2 style="margin:0;font-size:16px;font-weight:700;display:flex;align-items:center;gap:8px;">{ui_icon('layers', 17, '#0284c7')} Mounted Applications &amp; Runtime Grid</h2>
          <span class="ws-muted" style="font-size:12.5px;">Isolated apps in <code class="mono">ws-content/apps/</code> · <span id="ws_studio_match_cnt" class="tabular-nums">{len(apps)}</span> shown</span>
        </div>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <input id="ws_studio_search" type="search" class="ws-input" style="width:210px;padding:6px 10px;font-size:12.5px;" placeholder="Filter apps, folders, domains..." oninput="wsFilterStudioApps()" />
          <div class="ws-segmented" role="tablist" aria-label="Framework filter">
            <button type="button" class="ws-seg-btn is-active" data-fw-filter="all" onclick="wsSetStudioFw(this)">All</button>
            <button type="button" class="ws-seg-btn" data-fw-filter="laravel" onclick="wsSetStudioFw(this)">Laravel</button>
            <button type="button" class="ws-seg-btn" data-fw-filter="react" onclick="wsSetStudioFw(this)">React</button>
            <button type="button" class="ws-seg-btn" data-fw-filter="nodejs" onclick="wsSetStudioFw(this)">Node.js</button>
            <button type="button" class="ws-seg-btn" data-fw-filter="python" onclick="wsSetStudioFw(this)">Python</button>
            <button type="button" class="ws-seg-btn" data-fw-filter="android-pwa" onclick="wsSetStudioFw(this)">Android</button>
          </div>
        </div>
      </div>
      <div id="ws_studio_grid" class="ws-grid-3">
        {app_cards}
      </div>
      <div id="ws_studio_empty_filter" class="ws-card ws-muted" style="display:none;text-align:center;padding:24px;margin-top:12px;">No Studio apps match that filter.</div>
    </div>

    {detail_panel}
    {demo_card}

    <div id="ws_studio_workspace" style="margin-top:8px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:14px;">
        <h2 style="margin:0;font-size:15.5px;font-weight:700;display:flex;align-items:center;gap:8px;">{ui_icon('sliders', 16, '#0284c7')} Provisioning, Routing &amp; Domain Workspace</h2>
        <div class="ws-segmented" role="tablist" aria-label="Studio workspace tools">
          <button type="button" id="ws_tab_btn_create" class="ws-seg-btn{' is-active' if requested_panel == 'create' else ''}" onclick="wsStudioSwitchPanel('create', false)">{ui_icon('plus', 13)} Create Project</button>
          <button type="button" id="ws_tab_btn_upload" class="ws-seg-btn{' is-active' if requested_panel == 'upload' else ''}" onclick="wsStudioSwitchPanel('upload', false)">{ui_icon('upload', 13)} Upload .ZIP</button>
          <button type="button" id="ws_tab_btn_domains" class="ws-seg-btn{' is-active' if requested_panel == 'domains' else ''}" onclick="wsStudioSwitchPanel('domains', false)">{ui_icon('globe', 13)} Domains &amp; DNS ({len(domain_records)})</button>
          <button type="button" id="ws_tab_btn_routing" class="ws-seg-btn{' is-active' if requested_panel == 'routing' else ''}" onclick="wsStudioSwitchPanel('routing', false)">{ui_icon('link', 13)} Homepage Routing</button>
          <button type="button" id="ws_tab_btn_blueprints" class="ws-seg-btn{' is-active' if requested_panel == 'blueprints' else ''}" onclick="wsStudioSwitchPanel('blueprints', false)">{ui_icon('layers', 13)} Blueprints ({len(ENTERPRISE_BLUEPRINTS)})</button>
        </div>
      </div>

      <div id="ws_panel_create" class="ws-card" style="display:{panel_create_display};">
        <h3 class="ws-card-title">{ui_icon('plus', 16, '#0284c7')} Create, Run &amp; Publish Project in Folder</h3>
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
        </form>
      </div>

      <div id="ws_panel_upload" class="ws-card" style="display:{panel_upload_display};">
        <h3 class="ws-card-title">{ui_icon('upload', 16, '#0284c7')} Upload External Project (.zip)</h3>
        <p class="ws-muted" style="margin-top:0;">Upload any Laravel archive (<code>routes/web.php</code>, <code>resources/views</code>), React/Vite project (<code>package.json</code>), Node.js server (<code>server.js</code>), or Python bundle into its own isolated folder.</p>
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
            <label class="ws-label">Project Bundle (.zip)</label>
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

      <div id="ws_panel_domains" class="ws-card" style="display:{panel_domains_display};">
        {domains_panel_inner}
      </div>

      <div id="ws_panel_routing" class="ws-card" style="display:{panel_routing_display};">
        {routing_panel_inner}
      </div>

      <div id="ws_panel_blueprints" style="display:{panel_blueprints_display};">
        <div class="ws-grid-4">{bp_cards}</div>
      </div>
    </div>

    <script>
      var wsCurrentFwFilter = 'all';
      function wsSetStudioFw(btn) {{
        wsCurrentFwFilter = btn.getAttribute('data-fw-filter') || 'all';
        document.querySelectorAll('[data-fw-filter]').forEach(function(b) {{
          b.classList.toggle('is-active', b === btn);
        }});
        wsFilterStudioApps();
      }}
      function wsFilterStudioApps() {{
        var qEl = document.getElementById('ws_studio_search');
        var q = qEl ? qEl.value.trim().toLowerCase() : '';
        var cards = document.querySelectorAll('.ws-studio-app-card');
        var visible = 0;
        cards.forEach(function(card) {{
          var fw = card.getAttribute('data-fw') || '';
          var hay = card.getAttribute('data-search') || '';
          var okFw = (wsCurrentFwFilter === 'all' || fw === wsCurrentFwFilter);
          var okQ = (!q || hay.indexOf(q) !== -1);
          var show = okFw && okQ;
          card.style.display = show ? 'flex' : 'none';
          if (show) visible++;
        }});
        var cntEl = document.getElementById('ws_studio_match_cnt');
        if (cntEl) cntEl.textContent = String(visible);
        var emptyEl = document.getElementById('ws_studio_empty_filter');
        if (emptyEl) emptyEl.style.display = (cards.length > 0 && visible === 0) ? 'block' : 'none';
      }}
      function wsStudioSwitchPanel(key, shouldScroll) {{
        var keys = ['create', 'upload', 'domains', 'routing', 'blueprints'];
        keys.forEach(function(k) {{
          var p = document.getElementById('ws_panel_' + k);
          var b = document.getElementById('ws_tab_btn_' + k);
          if (p) p.style.display = (k === key) ? 'block' : 'none';
          if (b) b.classList.toggle('is-active', k === key);
        }});
        if (shouldScroll) {{
          var ws = document.getElementById('ws_studio_workspace');
          if (ws) ws.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
        }}
      }}
      function wsStudioToggleBind() {{
        var el = document.getElementById('ws_studio_bind_type');
        if (!el) return;
        var k = el.value;
        document.getElementById('ws_studio_domain_box').style.display = (k === 'domain') ? 'block' : 'none';
        document.getElementById('ws_studio_sub_box').style.display = (k === 'subdomain') ? 'grid' : 'none';
      }}
      function wsToggleNewAppDb() {{
        var el = document.getElementById('ws_new_app_db_eng');
        if (!el) return;
        var v = el.value;
        document.getElementById('ws_new_app_db_sql_a').style.display = (v === 'sqlite') ? 'block' : 'none';
        document.getElementById('ws_new_app_db_sql_b').style.display = (v === 'sqlite') ? 'block' : 'none';
        document.getElementById('ws_new_app_db_ext').style.display = (v === 'mysql' || v === 'postgresql' || v === 'mariadb') ? 'grid' : 'none';
      }}
    </script>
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

    total_records = sum(int(c.get("record_count", 0)) for c in cols)
    public_count = sum(1 for c in cols if c.get("public_read"))

    col_rows = ""
    for c in cols:
        endpoint = f"/ws-json/app/v1/collections/{c['slug']}"
        is_sel = c["slug"] == selected_slug
        access_lbl = (
            f'<span class="ws-status-label ws-status-ok">{ui_icon("globe", 12, "#15803d")} Public Read</span>'
            if c["public_read"]
            else f'<span class="ws-status-label ws-status-info">{ui_icon("lock", 12, "#0369a1")} API Key</span>'
        )
        row_bg = ' style="background:#f8fafc;"' if is_sel else ""
        col_rows += f"""
        <tr class="ws-baas-row"{row_bg} data-search="{esc_attr((c['label'] + ' ' + c['slug']).lower())}">
          <td>
            <strong>{esc_html(c['label'])}</strong>
            <div class="mono ws-muted" style="font-size:12px;">{esc_html(c['slug'])}</div>
          </td>
          <td>
            <div style="display:flex;align-items:center;gap:6px;">
              <code class="mono" style="font-size:12px;">{esc_html(endpoint)}</code>
              <button type="button" class="ws-btn ws-btn-sm" onclick="wsCopyText('{esc_attr(endpoint)}', this)" title="Copy REST endpoint">{ui_icon('copy', 12)}</button>
            </div>
          </td>
          <td class="tabular-nums mono">{c['record_count']}</td>
          <td>{access_lbl}</td>
          <td>
            <div style="display:flex;gap:6px;">
              <a href="/ws-admin/baas-models?collection={esc_attr(c['slug'])}" class="ws-btn ws-btn-sm{' ws-btn-dark' if is_sel else ''}">Browse</a>
              <a href="/ws-admin/baas-models?delete_col={esc_attr(c['slug'])}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a>
            </div>
          </td>
        </tr>
        """
    if not col_rows:
        col_rows = '<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:24px;">No custom collections yet. Create a collection on the right to expose instant REST CRUD endpoints.</td></tr>'

    records_panel = ""
    if selected_slug:
        recs = list_collection_records(selected_slug, limit=25)
        rec_rows = "".join(
            f"""
            <tr>
              <td class="tabular-nums mono">#{r['id']}</td>
              <td class="mono" style="font-size:12px;word-break:break-word;">{esc_html(json.dumps(r['data']))}</td>
              <td class="ws-muted mono" style="font-size:12px;white-space:nowrap;">{esc_html(r['created_at'])}</td>
              <td><a href="/ws-admin/baas-models?collection={esc_attr(selected_slug)}&delete_rec={r['id']}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a></td>
            </tr>
            """
            for r in recs
        ) or '<tr><td colspan="4" class="ws-muted" style="text-align:center;padding:16px;">No records inserted yet. Insert your first JSON payload above.</td></tr>'

        records_panel = f"""
        <div class="ws-card" style="margin-top:20px;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px;">
            <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('database', 16, '#0284c7')} Records in <code class="mono">{esc_html(selected_slug)}</code></h3>
            <a href="/ws-json/app/v1/collections/{esc_attr(selected_slug)}" target="_blank" class="ws-btn ws-btn-sm">{ui_icon('external', 12)} View Live JSON</a>
          </div>
          <form method="post" action="/ws-admin/baas-models?collection={esc_attr(selected_slug)}" style="display:flex;gap:10px;margin-bottom:14px;flex-wrap:wrap;">
            <input type="hidden" name="action" value="insert_record" />
            <input type="hidden" name="collection_slug" value="{esc_attr(selected_slug)}" />
            <input id="ws_baas_rec_input" class="ws-input mono" style="flex:1;min-width:240px;" type="text" name="record_json" placeholder='{{"title": "Sample Item", "price": 99}}' required />
            <button type="submit" class="ws-btn ws-btn-primary">{ui_icon('plus', 13)} Insert JSON Record</button>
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
        <h1 class="ws-page-title">{ui_icon('layers', 22, '#0284c7')} Backend Data Models (Headless BaaS)</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Create custom database collections with automatic REST CRUD endpoints at <code class="mono">/ws-json/app/v1/collections/&lt;slug&gt;</code>.</p>
      </div>
      <a href="/ws-json/app/v1/" target="_blank" class="ws-btn">{ui_icon('external', 14)} Inspect Gateway JSON</a>
    </div>

    {studio_subnav_tabs("baas-models")}

    <div class="ws-grid-3" style="margin-bottom:20px;">
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Active Collections</div>
          <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{len(cols)}</div>
        </div>
        <div class="ws-icon-box" style="background:#eff6ff;color:#0284c7;">{ui_icon('layers', 20, '#0284c7')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Total JSON Records</div>
          <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{total_records}</div>
        </div>
        <div class="ws-icon-box" style="background:#f0fdf4;color:#15803d;">{ui_icon('database', 20, '#15803d')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Public / API Key Models</div>
          <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{public_count} <span class="ws-muted" style="font-size:13px;font-weight:500;">/ {max(0, len(cols) - public_count)}</span></div>
        </div>
        <div class="ws-icon-box" style="background:#fff7ed;color:#b45309;">{ui_icon('key', 20, '#b45309')}</div>
      </div>
    </div>

    <div style="display:grid;grid-template-columns:minmax(0,1.65fr) minmax(290px,1fr);gap:20px;align-items:start;">
      <div style="min-width:0;">
        <div class="ws-card" style="padding:18px 20px;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
            <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('server', 16, '#0284c7')} Collection Directory</h3>
            <input type="search" class="ws-input" style="width:210px;padding:6px 10px;font-size:12.5px;" placeholder="Search collections..." oninput="wsFilterBaasCols(this.value)" />
          </div>
          <div class="ws-table-wrap">
            <table class="ws-table">
              <thead><tr><th>Collection</th><th>REST API Endpoint</th><th>Records</th><th>Access</th><th>Actions</th></tr></thead>
              <tbody>{col_rows}</tbody>
            </table>
          </div>
        </div>
        {records_panel}
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">{ui_icon('plus', 16, '#0284c7')} Create Data Model / Collection</h3>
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
            <label style="display:flex;align-items:center;gap:8px;font-weight:600;font-size:13px;">
              <input type="checkbox" name="public_read" value="1" /> Allow Public GET Reads (no API key required)
            </label>
          </div>
          <button type="submit" class="ws-btn ws-btn-primary" style="width:100%;">Create Collection &amp; REST API</button>
        </form>
      </div>
    </div>

    <script>
      function wsFilterBaasCols(q) {{
        var val = (q || '').trim().toLowerCase();
        document.querySelectorAll('.ws-baas-row').forEach(function(tr) {{
          var hay = tr.getAttribute('data-search') || '';
          tr.style.display = (!val || hay.indexOf(val) !== -1) ? '' : 'none';
        }});
      }}
      function wsCopyText(txt, btn) {{
        if (!navigator.clipboard) return;
        navigator.clipboard.writeText(txt).then(function() {{
          var orig = btn.innerHTML;
          btn.textContent = 'Copied';
          setTimeout(function() {{ btn.innerHTML = orig; }}, 1200);
        }});
      }}
    </script>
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
        f'<td class="ws-muted mono tabular-nums" style="font-size:12px;">{esc_html(h.get("built_at", ""))}</td>'
        f'</tr>'
        for h in history
    ) or '<tr><td colspan="4" class="ws-muted" style="text-align:center;padding:18px;">No builds generated yet. Choose a platform target above to build your package.</td></tr>'

    apk_note = (
        "Direct signed <code>.apk</code> compilation ready on host SDK."
        if has_apk_sdk
        else "Exports complete Android Studio Kotlin + Jetpack Compose + Gradle APK project + CI pipeline (host Android SDK not preinstalled)."
    )

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">{ui_icon('box', 22, '#0284c7')} Multi-OS Mobile &amp; Desktop Builder</h1>
        <p class="ws-muted" style="margin:4px 0 0;">One-click generation of Android, iPhone (iOS), macOS, Windows, Linux, Flutter, Electron, PWA &amp; Laravel SDK packages wired to your Workshop backend.</p>
      </div>
      <a href="/ws-admin/api-keys" class="ws-btn">{ui_icon('key', 14)} Manage App API Keys</a>
    </div>

    {studio_subnav_tabs("app-builder")}

    <form method="post" action="/ws-admin/app-builder">
      <div style="display:grid;grid-template-columns:minmax(0,2fr) minmax(260px,1fr);gap:20px;align-items:stretch;margin-bottom:20px;">
        <div class="ws-card">
          <h3 class="ws-card-title">{ui_icon('sliders', 16, '#0284c7')} 1. Enterprise Application Identity &amp; Backend Binding</h3>
          <div class="ws-grid-3">
            <div class="ws-field">
              <label class="ws-label">Software / App Name</label>
              <input id="ws_b_name" class="ws-input" type="text" name="app_name" value="Pulse Android Hub" required oninput="wsSyncBuilderPreview()" />
            </div>
            <div class="ws-field">
              <label class="ws-label">Company Bundle / Package ID</label>
              <input id="ws_b_bundle" class="ws-input mono" type="text" name="bundle_id" value="org.workshop.demoandroid" required oninput="wsSyncBuilderPreview()" />
            </div>
            <div class="ws-field">
              <label class="ws-label">Release Version</label>
              <input id="ws_b_ver" class="ws-input mono" type="text" name="version" value="1.0.0" required oninput="wsSyncBuilderPreview()" />
            </div>
            <div class="ws-field">
              <label class="ws-label">Workshop Backend Base URL</label>
              <input id="ws_b_url" class="ws-input mono" type="url" name="backend_url" value="{esc_attr(site_url)}" required oninput="wsSyncBuilderPreview()" />
            </div>
            <div class="ws-field">
              <label class="ws-label">Target Data Collection (Live Sync)</label>
              <select id="ws_b_col" name="collection_slug" class="ws-select" onchange="wsSyncBuilderPreview()">{col_opts}</select>
            </div>
            <div class="ws-field">
              <label class="ws-label">Embedded Web / App Portal</label>
              <select name="mounted_app_slug" class="ws-select">{app_opts}</select>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding-top:4px;">
            <label class="ws-label" style="margin:0;">Brand Accent Color:</label>
            <input id="ws_b_color" type="color" name="accent_color" value="#0f766e" oninput="wsSyncBuilderPreview()" style="height:32px;width:48px;border:1px solid #cbd5e1;border-radius:5px;padding:2px;cursor:pointer;" />
            <span class="ws-muted" style="font-size:12.5px;">Synced to Android adaptive icons, PWA manifest, and desktop installers.</span>
          </div>
        </div>

        <div class="ws-card" style="display:flex;flex-direction:column;justify-content:space-between;background:#f8fafc;">
          <div>
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#64748b;margin-bottom:12px;">Live Bundle Manifest Preview</div>
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:14px;">
              <div id="ws_prev_badge" style="width:48px;height:48px;border-radius:12px;background:#0f766e;color:#ffffff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:18px;flex-shrink:0;">P</div>
              <div style="min-width:0;">
                <div id="ws_prev_name" style="font-size:16px;font-weight:700;color:#0f172a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">Pulse Android Hub</div>
                <div id="ws_prev_bundle" class="mono ws-muted" style="font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">org.workshop.demoandroid</div>
              </div>
            </div>
            <div style="display:grid;gap:6px;font-size:12px;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px;">
              <div style="display:flex;justify-content:space-between;"><span class="ws-muted">Release Tag</span><code id="ws_prev_ver" class="mono">v1.0.0</code></div>
              <div style="display:flex;justify-content:space-between;"><span class="ws-muted">Live Collection</span><code id="ws_prev_col" class="mono">mobile_tasks</code></div>
              <div style="display:flex;justify-content:space-between;gap:8px;"><span class="ws-muted">Gateway</span><code id="ws_prev_url" class="mono" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc_html(site_url)}</code></div>
            </div>
          </div>
          <div class="ws-muted" style="font-size:11.5px;margin-top:12px;">Builds completed: <strong class="tabular-nums">{len(history)}</strong></div>
        </div>
      </div>

      <div class="ws-card" style="margin-bottom:20px;border-color:#bae6fd;background:linear-gradient(135deg,#ffffff 0%,#f0f9ff 100%);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:16px;padding:16px 20px;">
        <div style="display:flex;align-items:center;gap:12px;">
          <div class="ws-icon-box" style="background:#e0f2fe;color:#0284c7;">{ui_icon('box', 20, '#0284c7')}</div>
          <div>
            <h3 style="margin:0 0 4px;font-size:15.5px;">One-Click All-Platforms Enterprise Suite</h3>
            <p class="ws-muted" style="margin:0;font-size:13px;">Generates Android Studio Kotlin, Flutter, iOS SwiftUI, Windows, macOS, Linux, Electron, PWA &amp; Laravel SDK inside one monorepo ZIP.</p>
          </div>
        </div>
        <button type="submit" name="target_os" value="all-in-one" class="ws-btn ws-btn-primary">{ui_icon('download', 14)} Build All Platforms (.zip)</button>
      </div>

      <div class="ws-grid-3" style="margin-bottom:24px;">
        <div class="ws-card">
          <h3 class="ws-card-title">{tech_icon('android-pwa', 20)} Mobile Operating Systems</h3>
          <p class="ws-muted" style="margin-top:0;font-size:12.5px;">{apk_note}</p>
          <div style="display:grid;gap:8px;">
            <button type="submit" name="target_os" value="android-apk" class="ws-btn ws-btn-primary">{ui_icon('download', 14)} Download Android Package</button>
            <button type="submit" name="target_os" value="android" class="ws-btn ws-btn-dark">{ui_icon('code', 14)} Android Studio Kotlin Suite (.zip)</button>
            <button type="submit" name="target_os" value="flutter" class="ws-btn">{ui_icon('layers', 14)} Flutter Project (.zip)</button>
            <button type="submit" name="target_os" value="ios" class="ws-btn">{ui_icon('box', 14)} iPhone / iOS SwiftUI (.zip)</button>
          </div>
        </div>

        <div class="ws-card">
          <h3 class="ws-card-title">{ui_icon('server', 18, '#0284c7')} Desktop Operating Systems</h3>
          <p class="ws-muted" style="margin-top:0;font-size:12.5px;">Desktop installers &amp; source bundles for Windows, macOS Universal &amp; Linux Debian/Ubuntu.</p>
          <div style="display:grid;gap:8px;">
            <button type="submit" name="target_os" value="windows" class="ws-btn ws-btn-primary">{ui_icon('download', 14)} Windows Desktop Package (.zip)</button>
            <button type="submit" name="target_os" value="macos" class="ws-btn ws-btn-dark">{ui_icon('box', 14)} macOS .app + .dmg Builder (.zip)</button>
            <button type="submit" name="target_os" value="linux" class="ws-btn ws-btn-dark">{ui_icon('terminal', 14)} Linux Desktop + .deb Suite (.zip)</button>
          </div>
        </div>

        <div class="ws-card">
          <h3 class="ws-card-title">{tech_icon('laravel', 20)} Web, Electron &amp; Framework SDKs</h3>
          <p class="ws-muted" style="margin-top:0;font-size:12.5px;">Offline-ready installable PWA (Android, iOS &amp; Desktop), Electron &amp; Laravel SDK.</p>
          <div style="display:grid;gap:8px;">
            <button type="submit" name="target_os" value="pwa" class="ws-btn ws-btn-dark">{ui_icon('globe', 14)} Installable PWA (iOS / Android / Web)</button>
            <button type="submit" name="target_os" value="electron" class="ws-btn">{ui_icon('box', 14)} Electron Multi-OS (Win / Mac / Linux)</button>
            <button type="submit" name="target_os" value="laravel-sdk" class="ws-btn">{ui_icon('code', 14)} Laravel PHP Enterprise SDK</button>
          </div>
        </div>
      </div>
    </form>

    <div class="ws-card">
      <h3 class="ws-card-title">{ui_icon('activity', 16, '#0284c7')} Enterprise Software Build History</h3>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead><tr><th>Application &amp; Bundle ID</th><th>Platform Target</th><th>Generated Package</th><th>Built At</th></tr></thead>
          <tbody>{hist_rows}</tbody>
        </table>
      </div>
    </div>

    <script>
      function wsSyncBuilderPreview() {{
        var n = document.getElementById('ws_b_name').value || 'Workshop App';
        var b = document.getElementById('ws_b_bundle').value || 'org.workshop.app';
        var v = document.getElementById('ws_b_ver').value || '1.0.0';
        var u = document.getElementById('ws_b_url').value || '';
        var c = document.getElementById('ws_b_col').value || 'posts';
        var color = document.getElementById('ws_b_color').value || '#0f766e';
        document.getElementById('ws_prev_name').textContent = n;
        document.getElementById('ws_prev_bundle').textContent = b;
        document.getElementById('ws_prev_ver').textContent = 'v' + v;
        document.getElementById('ws_prev_col').textContent = c;
        document.getElementById('ws_prev_url').textContent = u;
        var badge = document.getElementById('ws_prev_badge');
        badge.style.background = color;
        badge.textContent = n.trim().charAt(0).toUpperCase() || 'W';
      }}
    </script>
    """
    return render_admin_shell("Desktop & OS App Builder", "app-studio", body, user, notice, error, active_submenu="app-builder")


def view_api_keys(user: dict[str, Any], notice: str = "", error: str = "", new_key: str = "") -> str:
    keys = list_app_api_keys()
    hooks = list_webhooks()
    site_url = str(get_option("siteurl", "http://localhost:3000")).rstrip("/")

    banner = ""
    if new_key:
        banner = f"""
        <div class="ws-card" style="margin-bottom:20px;background:#f0fdf4;border-color:#86efac;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;">
            <h3 style="margin:0;color:#166534;font-size:15px;">New API Key Created — Copy Now</h3>
            <button type="button" class="ws-btn ws-btn-sm ws-btn-primary" onclick="wsCopyKeyVal('{esc_attr(new_key)}', this)">{ui_icon('copy', 12)} Copy Secret Key</button>
          </div>
          <p style="margin:0 0 8px;font-size:13px;color:#166534;">This key is stored as a SHA-256 hash and will not be shown again:</p>
          <code class="mono" style="display:block;padding:10px 12px;background:#ffffff;border:1px solid #bbf7d0;border-radius:6px;font-size:13.5px;user-select:all;">{esc_html(new_key)}</code>
        </div>
        """

    key_rows = "".join(
        f'<tr>'
        f'<td><strong>{esc_html(k["name"])}</strong></td>'
        f'<td class="mono">{esc_html(k["key_prefix"])}</td>'
        f'<td class="mono" style="font-size:12px;">{esc_html(k["scopes"])}</td>'
        f'<td class="ws-muted mono" style="font-size:12px;">{esc_html(k["last_used"] or "Never")}</td>'
        f'<td><a href="/ws-admin/api-keys?revoke={k["id"]}" class="ws-btn ws-btn-sm ws-btn-danger">Revoke</a></td>'
        f'</tr>'
        for k in keys
    ) or '<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:18px;">No App API keys created yet. Generate a key above.</td></tr>'

    hook_rows = "".join(
        f'<tr><td class="mono" style="font-size:12.5px;">{esc_html(h["event_name"])}</td><td class="mono" style="font-size:12px;word-break:break-all;">{esc_html(h["target_url"])}</td><td><a href="/ws-admin/api-keys?del_hook={h["id"]}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a></td></tr>'
        for h in hooks
    ) or '<tr><td colspan="3" class="ws-muted" style="text-align:center;padding:18px;">No webhooks registered.</td></tr>'

    snippet_curl = f'curl -H "X-Workshop-Key: YOUR_API_KEY" \\\n  {site_url}/ws-json/app/v1/collections/mobile_tasks'
    snippet_js = f"const res = await fetch('{site_url}/ws-json/app/v1/collections/mobile_tasks', {{\n  headers: {{ 'X-Workshop-Key': 'YOUR_API_KEY' }}\n}});\nconst data = await res.json();"
    snippet_py = f"import requests\nr = requests.get('{site_url}/ws-json/app/v1/collections/mobile_tasks', headers={{'X-Workshop-Key': 'YOUR_API_KEY'}})\nprint(r.json())"
    snippet_php = f"$response = Http::withHeaders(['X-Workshop-Key' => config('workshop.key')])\n  ->get('{site_url}/ws-json/app/v1/collections/mobile_tasks');"

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">{ui_icon('key', 22, '#0284c7')} API Keys &amp; Outbound Webhooks</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Authenticate desktop clients, Android/iPhone apps, and external Laravel servers via <code class="mono">X-Workshop-Key</code>.</p>
      </div>
      <a href="/ws-admin/baas-models" class="ws-btn">{ui_icon('layers', 14)} View BaaS Models</a>
    </div>

    {studio_subnav_tabs("api-keys")}

    <div class="ws-grid-3" style="margin-bottom:20px;">
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Active API Keys</div>
          <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{len(keys)}</div>
        </div>
        <div class="ws-icon-box" style="background:#fff7ed;color:#b45309;">{ui_icon('key', 20, '#b45309')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Outbound Webhooks</div>
          <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{len(hooks)}</div>
        </div>
        <div class="ws-icon-box" style="background:#eff6ff;color:#0284c7;">{ui_icon('activity', 20, '#0284c7')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Header Authentication</div>
          <div class="mono" style="font-size:14px;font-weight:700;margin-top:6px;color:#0f172a;">X-Workshop-Key</div>
        </div>
        <div class="ws-icon-box" style="background:#f0fdf4;color:#15803d;">{ui_icon('lock', 20, '#15803d')}</div>
      </div>
    </div>

    {banner}

    <div class="ws-grid-2" style="align-items:start;margin-bottom:20px;">
      <div class="ws-card">
        <h3 class="ws-card-title">{ui_icon('key', 16, '#0284c7')} Scoped App API Keys</h3>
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
        <h3 class="ws-card-title">{ui_icon('globe', 16, '#0284c7')} Outbound Webhooks</h3>
        <form method="post" action="/ws-admin/api-keys" style="margin-bottom:16px;">
          <input type="hidden" name="action" value="add_webhook" />
          <div class="ws-grid-2">
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Event</label>
              <select name="event_name" class="ws-select">
                <option value="collection.record.created">collection.record.created</option>
                <option value="*">All Backend Events (*)</option>
              </select>
            </div>
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Public Target HTTPS URL</label>
              <input class="ws-input mono" type="url" name="target_url" placeholder="https://example.com/webhooks/workshop" required />
            </div>
          </div>
          <button type="submit" class="ws-btn ws-btn-dark" style="margin-top:12px;">Register Webhook</button>
        </form>
        <div class="ws-table-wrap">
          <table class="ws-table">
            <thead><tr><th>Event</th><th>Target URL</th><th>Action</th></tr></thead>
            <tbody>{hook_rows}</tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="ws-card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
        <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('code', 16, '#0284c7')} SDK Quick Authentication Snippets</h3>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <div class="ws-segmented">
            <button type="button" class="ws-seg-btn is-active" onclick="wsSwitchSdkTab('curl', this)">cURL</button>
            <button type="button" class="ws-seg-btn" onclick="wsSwitchSdkTab('js', this)">Fetch (JS)</button>
            <button type="button" class="ws-seg-btn" onclick="wsSwitchSdkTab('py', this)">Python</button>
            <button type="button" class="ws-seg-btn" onclick="wsSwitchSdkTab('php', this)">Laravel HTTP</button>
          </div>
          <button type="button" class="ws-btn ws-btn-sm" onclick="wsCopyActiveSnippet(this)">{ui_icon('copy', 12)} Copy</button>
        </div>
      </div>
      <pre id="ws_snip_curl" class="ws-sdk-snip mono" style="background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px;overflow:auto;margin:0;font-size:12.5px;">{esc_html(snippet_curl)}</pre>
      <pre id="ws_snip_js" class="ws-sdk-snip mono" style="display:none;background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px;overflow:auto;margin:0;font-size:12.5px;">{esc_html(snippet_js)}</pre>
      <pre id="ws_snip_py" class="ws-sdk-snip mono" style="display:none;background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px;overflow:auto;margin:0;font-size:12.5px;">{esc_html(snippet_py)}</pre>
      <pre id="ws_snip_php" class="ws-sdk-snip mono" style="display:none;background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px;overflow:auto;margin:0;font-size:12.5px;">{esc_html(snippet_php)}</pre>
    </div>

    <script>
      var wsActiveSnippetId = 'ws_snip_curl';
      function wsSwitchSdkTab(key, btn) {{
        wsActiveSnippetId = 'ws_snip_' + key;
        document.querySelectorAll('.ws-sdk-snip').forEach(function(pre) {{
          pre.style.display = (pre.id === wsActiveSnippetId) ? 'block' : 'none';
        }});
        if (btn && btn.parentElement) {{
          btn.parentElement.querySelectorAll('.ws-seg-btn').forEach(function(b) {{
            b.classList.toggle('is-active', b === btn);
          }});
        }}
      }}
      function wsCopyActiveSnippet(btn) {{
        var pre = document.getElementById(wsActiveSnippetId);
        if (pre) wsCopyKeyVal(pre.textContent || '', btn);
      }}
      function wsCopyKeyVal(txt, btn) {{
        if (!navigator.clipboard) return;
        navigator.clipboard.writeText(txt).then(function() {{
          var orig = btn.innerHTML;
          btn.textContent = 'Copied!';
          setTimeout(function() {{ btn.innerHTML = orig; }}, 1200);
        }});
      }}
    </script>
    """
    return render_admin_shell("API Keys & Webhooks", "app-studio", body, user, notice, error, active_submenu="api-keys")
