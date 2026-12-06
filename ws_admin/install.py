"""
Workshop Unified 5-Minute Installer & Upgrade (`ws_admin/install.py`).
Python equivalent of `wp-admin/install.php` allowing users to select ANY of the 6
supported database engines directly during installation, test connectivity live,
initialize WordPress-matched tables, and create the administrator account in one flow.
"""

import json
from typing import Any
from urllib.parse import quote

import ws_config
from ws_admin.setup_config import install_all_database_drivers, parse_cfg_from_form, render_engine_selector_fields
from ws_admin.templates import render_admin_shell
from ws_includes.auth import generate_strong_password, hash_password, validate_strong_password
from ws_includes.db import get_option, init_schema, is_site_installed, reset_connections, update_option, wsdb
from ws_includes.db_dialects import SUPPORTED_DATABASES, is_driver_available, test_database_connection
from ws_includes.db_manager import audit_wordpress_parity, get_database_stats
from ws_includes.formatting import esc_attr, esc_html, now_iso
from ws_includes.seed import seed_initial_data


def handle_install(
    method: str = "GET",
    query: dict[str, str] | None = None,
    form: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
    current_user: dict[str, Any] | None = None,
) -> tuple[int, str, str, dict[str, str]]:
    query = query or {}
    form = form or {}

    active_cfg = ws_config.get_db_config(mask_password=False)
    form_cfg = dict(active_cfg)
    notice = ""
    error = ""

    # Determine if site is already installed (gracefully handle empty/unconnected DB)
    db_reachable = True
    installed = False
    try:
        init_schema()
        installed = is_site_installed()
    except Exception as exc:
        db_reachable = False
        error = f"Database not yet initialized ({ws_config.WS_DB_ENGINE}): {exc}"

    # Allow administrators to reset to uninstalled state for testing the 5-minute install wizard
    if installed and current_user and current_user.get("user_role") == "administrator":
        if (method == "POST" and form.get("action") == "reset_install") or query.get("action") == "reset_install":
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(f"DELETE FROM {p}users")
            wsdb.execute(f"DELETE FROM {p}usermeta")
            return 302, "text/html", "", {"Location": "/ws-admin/install"}

    want_json = query.get("format") == "json"
    if not installed and method == "POST" and str(form.get("action", "")) == "install_drivers":
        ok, msg = install_all_database_drivers()
        ready_map = {ek: is_driver_available(ek) for ek in SUPPORTED_DATABASES}
        if want_json:
            return 200 if ok else 500, "application/json; charset=utf-8", json.dumps({"ok": ok, "message": msg, "drivers": ready_map}), {}
        if ok:
            notice = msg
        else:
            error = msg

    if not installed and method == "POST" and str(form.get("action", "")) != "install_drivers":
        site_title = str(form.get("site_title", "")).strip() or "Workshop"
        admin_user = str(form.get("user_login", "")).strip() or "admin"
        admin_pass = str(form.get("admin_password", "")).strip()
        admin_email = str(form.get("admin_email", "")).strip() or "admin@example.com"
        tagline = str(form.get("site_tagline", "")).strip() or ws_config.WS_DEFAULT_TAGLINE

        try:
            form_cfg = parse_cfg_from_form(form, active_cfg)
        except Exception as exc:
            error = str(exc)
            form_cfg = active_cfg

        if not error:
            ok_pw, pw_msg = validate_strong_password(admin_pass, admin_user)
            if not ok_pw:
                error = pw_msg

        if not error:
            ok, conn_msg = test_database_connection(form_cfg)
            if not ok:
                error = f"Database connection failed: {conn_msg}"
            else:
                try:
                    ws_config.save_db_config(form_cfg)
                    reset_connections()
                    init_schema()
                    db_reachable = True
                    p = ws_config.WS_TABLE_PREFIX
                    now = now_iso()
                    seed_initial_data(admin_login=admin_user, admin_password=admin_pass, admin_email=admin_email)
                    existing_admin = wsdb.get_row(
                        f"SELECT ID FROM {p}users WHERE user_role='administrator' ORDER BY ID ASC LIMIT 1"
                    )
                    if existing_admin:
                        wsdb.update(
                            f"UPDATE {p}users SET user_login = ?, user_pass = ?, user_nicename = ?, user_email = ?, display_name = ? WHERE ID = ?",
                            (admin_user, hash_password(admin_pass), admin_user.lower(), admin_email, admin_user, existing_admin["ID"]),
                        )
                    else:
                        wsdb.execute(
                            f"""
                            INSERT INTO {p}users (
                                user_login, user_pass, user_nicename, user_email, user_url,
                                user_registered, display_name, user_role, avatar_url
                            ) VALUES (?, ?, ?, ?, 'http://localhost:3000', ?, ?, 'administrator', '')
                            """,
                            (admin_user, hash_password(admin_pass), admin_user.lower(), admin_email, now, admin_user),
                        )
                    update_option("blogname", site_title)
                    update_option("blogdescription", tagline)
                    update_option("admin_email", admin_email)
                    update_option("ws_db_version", ws_config.WS_VERSION)
                    installed = True
                    eng_lbl = SUPPORTED_DATABASES.get(form_cfg["engine"], {}).get("label", form_cfg["engine"])
                    notice = f"Workshop has been installed on {eng_lbl} with prefix '{p}'. You can now log in as '{admin_user}'."
                except Exception as exc:
                    error = f"Installation failed: {exc}"

    if installed and db_reachable:
        site_title = str(get_option("blogname", "Workshop"))
        parity = audit_wordpress_parity()
        stats = get_database_stats()
        engine_label = parity["engine_label"]

        if current_user:
            body = f"""
            <div class="ws-page-header">
              <div>
                <h1 class="ws-page-title">Workshop Installation &amp; Database Overview</h1>
                <p class="ws-muted" style="margin:4px 0 0;">Site installed and connected to {esc_html(engine_label)}.</p>
              </div>
              <div style="display:flex;gap:8px;align-items:center;">
                <form method="POST" action="/ws-admin/install" style="margin:0;" onsubmit="return confirm('Reset site to uninstalled state to test first-time installation?');">
                  <input type="hidden" name="action" value="reset_install" />
                  <button type="submit" class="ws-btn" style="color:#b91c1c;border-color:#fca5a5;background:#fff5f5;">Reset to Uninstalled</button>
                </form>
                <a href="/ws-admin/setup-config" class="ws-btn">Switch / Migrate Database</a>
                <a href="/ws-admin/database" class="ws-btn ws-btn-primary">Open Database Manager</a>
              </div>
            </div>
            <div class="ws-grid-4" style="margin-bottom:18px;">
              <div class="ws-card">
                <div class="ws-muted">Active Engine</div>
                <div style="font-size:17px;font-weight:700;margin-top:4px;">{esc_html(engine_label)}</div>
                <div class="mono ws-muted" style="font-size:12px;margin-top:2px;">{esc_html(stats['server_version'])}</div>
              </div>
              <div class="ws-card">
                <div class="ws-muted">WordPress Core Parity</div>
                <div class="tabular-nums" style="font-size:24px;font-weight:700;color:#15803d;margin-top:4px;">{parity['parity_percent']}%</div>
                <div class="ws-muted" style="font-size:12px;">{parity['matched_tables']}/{parity['total_tables']} tables · {parity['matched_columns']}/{parity['total_columns']} cols</div>
              </div>
              <div class="ws-card">
                <div class="ws-muted">Table Prefix</div>
                <div class="mono" style="font-size:24px;font-weight:700;margin-top:4px;">{esc_html(ws_config.WS_TABLE_PREFIX)}</div>
                <div class="ws-muted" style="font-size:12px;">{stats['table_count']} managed tables</div>
              </div>
              <div class="ws-card">
                <div class="ws-muted">Database Footprint</div>
                <div class="tabular-nums" style="font-size:24px;font-weight:700;margin-top:4px;">{esc_html(stats['storage_size'])}</div>
                <div class="ws-muted tabular-nums" style="font-size:12px;">{stats['total_rows']} total records</div>
              </div>
            </div>
            <div class="ws-card">
              <h3 class="ws-card-title">{esc_html(site_title)} is Active</h3>
              <p class="ws-muted">Workshop <span class="mono">{ws_config.WS_VERSION}</span> is fully initialized. You can manage tables, inspect WordPress parity, edit rows, run SQL, or migrate to another database engine at any time.</p>
              <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:14px;">
                <a href="/ws-admin/database" class="ws-btn ws-btn-primary">Database Manager</a>
                <a href="/ws-admin/setup-config" class="ws-btn">Configure Another Database</a>
                <a href="/ws-admin/" class="ws-btn">Return to Dashboard</a>
              </div>
            </div>
            """
            return 200, "text/html; charset=utf-8", render_admin_shell("Install", "dashboard", body, current_user, notice, error), {}

        html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Installed — Workshop CMS</title>
        <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@600;700&display=swap" rel="stylesheet" />
        </head>
        <body style="font-family:'DM Sans',system-ui,sans-serif;max-width:600px;margin:60px auto;padding:24px;background:#f8fafc;color:#0f172a;">
          <div style="background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:28px;">
            <h1 style="margin-top:0;font-family:'Plus Jakarta Sans',sans-serif;font-size:22px;">{esc_html(notice or f'Workshop {ws_config.WS_VERSION} Installed')}</h1>
            <p style="color:#475569;font-size:14px;line-height:1.6;">
              <strong>Site:</strong> {esc_html(site_title)} &nbsp;·&nbsp;
              <strong>Database:</strong> {esc_html(engine_label)} (<code style="font-family:'JetBrains Mono',monospace;">{esc_html(ws_config.WS_TABLE_PREFIX)}</code>)
            </p>
            <p style="color:#15803d;font-weight:600;font-size:14px;">
              WordPress Core Parity: {parity['parity_percent']}% ({parity['matched_tables']}/{parity['total_tables']} tables verified)
            </p>
            <div style="margin-top:20px;display:flex;gap:12px;align-items:center;">
              <a href="/ws-login?redirect_to={quote('/ws-admin/')}" style="display:inline-block;background:#0f172a;color:#fff;padding:10px 18px;border-radius:6px;text-decoration:none;font-weight:600;font-size:13.5px;">Log In to Admin</a>
              <a href="/" style="color:#0284c7;text-decoration:none;font-weight:600;font-size:13.5px;">Visit Site</a>
            </div>
          </div>
        </body></html>"""
        return 200, "text/html; charset=utf-8", html, {}

    # Fresh Unified Multi-Database 5-Minute Install Screen (when DB has 0 users or is unconfigured)
    engine_fields_html = render_engine_selector_fields(form_cfg, show_test_btn=True)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Install Workshop CMS — Universal Database Setup</title>
  <link rel="icon" type="image/png" href="/ws-admin/images/workshop-logo.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet" />
  <style>
    * {{ box-sizing: border-box; }}
    body {{ font-family:'Inter',system-ui,sans-serif; background:#f8fafc; color:#0f172a; margin:0; padding:36px 20px; line-height:1.5; }}
    .wrap {{ max-width:960px; margin:0 auto; }}
    .header {{ display:flex; justify-content:space-between; align-items:flex-end; flex-wrap:wrap; gap:12px; margin-bottom:22px; }}
    .header h1 {{ margin:0; font-family:'Plus Jakarta Sans',sans-serif; font-size:26px; font-weight:800; letter-spacing:-0.02em; }}
    .ws-card {{ background:#fff; border:1px solid #e2e8f0; border-radius:10px; padding:24px; margin-bottom:18px; }}
    .ws-card-title {{ margin:0 0 14px; font-family:'Plus Jakarta Sans',sans-serif; font-size:16px; font-weight:700; color:#0f172a; }}
    .ws-field {{ margin-bottom:12px; }}
    .ws-label {{ display:block; font-weight:600; font-size:13px; margin-bottom:5px; color:#334155; }}
    .ws-input {{ width:100%; padding:9px 11px; border:1px solid #cbd5e1; border-radius:6px; font-size:13.5px; color:#0f172a; background:#fff; }}
    .mono {{ font-family:'JetBrains Mono',ui-monospace,monospace; }}
    .tabular-nums {{ font-variant-numeric:tabular-nums; }}
    .ws-btn {{ display:inline-block; padding:9px 16px; border:1px solid #cbd5e1; background:#fff; color:#0f172a; border-radius:6px; font-weight:600; font-size:13.5px; cursor:pointer; text-decoration:none; white-space:nowrap; }}
    .ws-btn-sm {{ padding:5px 10px; font-size:12px; }}
    .ws-btn-primary {{ background:#0f172a; border-color:#0f172a; color:#fff; }}
    .ws-muted {{ color:#64748b; font-size:13px; }}
    .ws-err {{ background:#fef2f2; border:1px solid #fecaca; color:#991b1b; padding:12px 14px; border-radius:8px; margin-bottom:16px; font-weight:600; font-size:13.5px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header">
      <div>
        <h1>Install Workshop CMS</h1>
        <div class="ws-muted" style="margin-top:4px;">01. Choose Your Database Engine &nbsp;·&nbsp; 02. Configure Site &amp; Admin Account &nbsp;·&nbsp; 100% WordPress Table Parity</div>
      </div>
      <a href="/ws-admin/setup-config" class="ws-btn ws-btn-sm">Advanced DB Setup</a>
    </div>

    {f'<div class="ws-err" style="background:#f0fdf4;border-color:#bbf7d0;color:#166534;">{esc_html(notice)}</div>' if notice else ''}
    {f'<div class="ws-err">{esc_html(error)}</div>' if error else ''}

    <form method="post" action="/ws-admin/install">
      <div class="ws-card">
        <h2 class="ws-card-title">01. Select Database Engine &amp; Connection</h2>
        {engine_fields_html}
      </div>

      <div class="ws-card">
        <h2 class="ws-card-title">02. Site Information &amp; Administrator Account</h2>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;">
          <div class="ws-field">
            <label class="ws-label" for="site_title">Site Title</label>
            <input id="site_title" class="ws-input" type="text" name="site_title" value="{esc_attr(str(form.get('site_title', 'My Workshop Site')))}" required />
          </div>
          <div class="ws-field">
            <label class="ws-label" for="site_tagline">Tagline</label>
            <input id="site_tagline" class="ws-input" type="text" name="site_tagline" value="{esc_attr(str(form.get('site_tagline', ws_config.WS_DEFAULT_TAGLINE)))}" />
          </div>
          <div class="ws-field">
            <label class="ws-label" for="user_login">Administrator Username</label>
            <input id="user_login" class="ws-input" type="text" name="user_login" value="{esc_attr(str(form.get('user_login', 'admin')))}" required />
          </div>
          <div class="ws-field">
            <label class="ws-label" for="admin_password">Administrator Strong Password</label>
            <div style="display:flex;gap:8px;align-items:center;">
              <input id="admin_password" class="ws-input mono" type="password" name="admin_password" placeholder="Min 10 chars: A-Z, a-z, 0-9, symbol" required style="flex:1;" />
              <button type="button" class="ws-btn ws-btn-sm" onclick="wsGenInstallPw();">Generate</button>
              <button type="button" class="ws-btn ws-btn-sm" onclick="var i=document.getElementById('admin_password');if(i.type==='password'){{i.type='text';this.textContent='Hide';}}else{{i.type='password';this.textContent='Show';}}">Show</button>
            </div>
            <div id="wsPwMeter" class="ws-muted" style="font-size:12px;margin-top:4px;">Requires 10+ characters with uppercase, lowercase, number, and symbol.</div>
          </div>
          <div class="ws-field">
            <label class="ws-label" for="admin_email">Administrator Email</label>
            <input id="admin_email" class="ws-input" type="email" name="admin_email" value="{esc_attr(str(form.get('admin_email', 'admin@example.com')))}" required />
          </div>
        </div>
        <div style="margin-top:14px;padding-top:14px;border-top:1px solid #e2e8f0;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
          <span class="ws-muted">Automatically initializes all 12 WordPress-matched core tables and enterprise extensions.</span>
          <button type="submit" class="ws-btn ws-btn-primary">Install Workshop CMS</button>
        </div>
      </div>
    </form>
  </div>
  <script>
    function wsGenInstallPw() {{
      var u='ABCDEFGHJKLMNPQRSTUVWXYZ', l='abcdefghijkmnopqrstuvwxyz', d='23456789', s='!@#$%&*-_=+?';
      var all=u+l+d+s, arr=[u[Math.floor(Math.random()*u.length)], l[Math.floor(Math.random()*l.length)], d[Math.floor(Math.random()*d.length)], s[Math.floor(Math.random()*s.length)]];
      for (var i=4; i<16; i++) arr.push(all[Math.floor(Math.random()*all.length)]);
      arr.sort(function(){{ return Math.random()-0.5; }});
      var el = document.getElementById('admin_password');
      if (el) {{ el.value = arr.join(''); el.type = 'text'; wsCheckPwMeter(el.value); }}
    }}
    function wsCheckPwMeter(v) {{
      var m = document.getElementById('wsPwMeter');
      if (!m) return;
      var ok = v.length >= 10 && /[A-Z]/.test(v) && /[a-z]/.test(v) && /[0-9]/.test(v) && /[^A-Za-z0-9\s]/.test(v);
      m.style.color = ok ? '#15803d' : '#b45309';
      m.textContent = ok ? 'Strong password ready (' + v.length + ' chars).' : 'Needs 10+ chars with A-Z, a-z, 0-9 & symbol.';
    }}
    var pwIn = document.getElementById('admin_password');
    if (pwIn) pwIn.addEventListener('input', function(){{ wsCheckPwMeter(pwIn.value); }});
  </script>
</body>
</html>"""
    return 200, "text/html; charset=utf-8", html, {}


def handle_upgrade(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    init_schema()
    update_option("ws_db_version", ws_config.WS_VERSION)
    parity = audit_wordpress_parity()
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Database Upgrade Complete</h1></div>
    <div class="ws-card" style="max-width:600px;">
      <p>Your Workshop database on <strong>{esc_html(parity['engine_label'])}</strong> has been verified and upgraded to schema version <strong class="mono">{ws_config.WS_VERSION}</strong>.</p>
      <p><strong>WordPress Parity:</strong> <span class="tabular-nums">{parity['matched_tables']}/{parity['total_tables']}</span> tables (<span class="tabular-nums">{parity['parity_percent']}%</span>).</p>
      <a href="/ws-admin/database" class="ws-btn ws-btn-primary">Open Database Manager</a>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Upgrade Workshop", "dashboard", body, current_user), {}
