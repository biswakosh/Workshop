"""
Workshop Multi-Database Configuration Wizard (`ws_admin/setup_config.py`).
Python equivalent of `wp-admin/setup-config.php` supporting SQLite, MySQL, MariaDB,
PostgreSQL, Microsoft SQL Server, and Oracle Database with saved profiles,
AJAX connection testing, dialect SQL export, and live data migration.
"""

import json
from typing import Any
from urllib.parse import quote

import ws_config
from ws_admin.templates import render_admin_shell
from ws_includes.db import init_schema, is_site_installed, reset_connections
from ws_includes.db_dialects import (
    SUPPORTED_DATABASES,
    get_schema_statements,
    is_driver_available,
    test_database_connection,
    validate_prefix,
)
from ws_includes.db_manager import (
    audit_wordpress_parity,
    delete_db_profile,
    get_profile_with_secret,
    list_db_profiles,
    migrate_database,
    save_db_profile,
)
from ws_includes.formatting import esc_attr, esc_html


def parse_cfg_from_form(form: dict[str, Any], base_cfg: dict[str, Any]) -> dict[str, Any]:
    engine = str(form.get("engine") or base_cfg.get("engine") or "sqlite").lower().strip()
    if engine not in SUPPORTED_DATABASES:
        engine = "sqlite"
    default_port = int(SUPPORTED_DATABASES[engine].get("default_port", 0) or 0)
    raw_port = str(form.get("port") or "").strip()
    try:
        port = int(raw_port) if raw_port else default_port
    except Exception:
        port = default_port

    raw_pw = str(form.get("password", ""))
    if raw_pw == "••••••••":
        pw = str(base_cfg.get("password", ""))
    else:
        pw = raw_pw

    prefix = validate_prefix(str(form.get("prefix") or base_cfg.get("prefix") or "ws_"))
    return {
        "engine": engine,
        "host": str(form.get("host") or base_cfg.get("host") or "127.0.0.1").strip() or "127.0.0.1",
        "port": port,
        "database": str(form.get("database") or base_cfg.get("database") or "workshop").strip() or "workshop",
        "user": str(form.get("user") or base_cfg.get("user") or "").strip(),
        "password": pw,
        "ssl": bool(form.get("ssl")),
        "sqlite_path": str(form.get("sqlite_path") or base_cfg.get("sqlite_path") or "ws-content/workshop.db").strip(),
        "prefix": prefix,
    }


def install_all_database_drivers() -> tuple[bool, str]:
    """
    Ensure all external database drivers (PyMySQL, pg8000, python-tds, oracledb, cryptography)
    are installed into `ws_vendor` so all 6 SQL engines show Driver Ready even without system pip.
    """
    import importlib
    import subprocess
    import sys
    import tempfile
    import urllib.request

    pkgs_to_install: list[str] = []
    if not is_driver_available("mysql"):
        pkgs_to_install.append("pymysql")
    if not is_driver_available("postgresql"):
        pkgs_to_install.append("pg8000")
    if not is_driver_available("mssql"):
        pkgs_to_install.append("python-tds")
    if not is_driver_available("oracle"):
        pkgs_to_install.extend(["oracledb", "cryptography"])

    if not pkgs_to_install:
        return True, "All 6 database drivers are already installed and ready."

    vendor_dir = ws_config.BASE_DIR / "ws_vendor"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    if str(vendor_dir) not in sys.path:
        sys.path.insert(0, str(vendor_dir))

    pip_runner: list[str] = [sys.executable, "-m", "pip"]
    try:
        chk = subprocess.run(pip_runner + ["--version"], capture_output=True, text=True, timeout=10)
        has_pip = chk.returncode == 0
    except Exception:
        has_pip = False

    if not has_pip:
        from pathlib import Path as _Path
        pip_pyz = _Path(tempfile.gettempdir()) / "pip.pyz"
        if not pip_pyz.is_file():
            urllib.request.urlretrieve("https://bootstrap.pypa.io/pip/pip.pyz", str(pip_pyz))
        pip_runner = [sys.executable, str(pip_pyz)]

    cmd = pip_runner + ["install", "--no-cache-dir", "--target", str(vendor_dir)] + pkgs_to_install
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        importlib.invalidate_caches()
        ready = [k for k in SUPPORTED_DATABASES if is_driver_available(k)]
        if proc.returncode != 0 and len(ready) < len(SUPPORTED_DATABASES):
            err_tail = (proc.stderr or proc.stdout or "pip exited non-zero").strip()[-300:]
            return False, f"Partial install ({len(ready)}/6 ready): {err_tail}"
        return True, f"All {len(ready)}/{len(SUPPORTED_DATABASES)} database engines ready: {', '.join(ready)}"
    except Exception as exc:
        return False, f"Failed to install drivers: {exc}"


def render_engine_selector_fields(form_cfg: dict[str, Any], show_test_btn: bool = True) -> str:
    """Reusable 6-engine selector + connection form fields for both Installer and Setup Config."""
    cards = []
    for ek, meta in SUPPORTED_DATABASES.items():
        drv_ok = is_driver_available(ek)
        selected = form_cfg["engine"] == ek
        border = "#0f172a" if selected else "#e2e8f0"
        bg = "#f8fafc" if selected else "#ffffff"
        driver_label = meta["driver"]
        if ek == "postgresql" and drv_ok:
            try:
                import psycopg2  # type: ignore
                _ = psycopg2
                driver_label = "psycopg2"
            except Exception:
                driver_label = "pg8000"
        elif ek == "mssql" and drv_ok:
            try:
                import pymssql  # type: ignore
                _ = pymssql
                driver_label = "pymssql"
            except Exception:
                driver_label = "pytds"
        status_txt = f"Driver Ready · {driver_label}" if drv_ok else f"Missing {meta['driver']}"
        status_cls = "#15803d" if drv_ok else "#b91c1c"
        cards.append(
            f"""
            <label class="ws-db-card" data-engine="{ek}" style="display:block;border:1.5px solid {border};background:{bg};border-radius:8px;padding:14px;cursor:pointer;transition:border-color .15s,background-color .15s;">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;margin-bottom:6px;">
                <span style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:14px;color:#0f172a;">
                  <input type="radio" name="engine" value="{ek}" {'checked' if selected else ''} onchange="wsSelectDbEngine('{ek}', {meta['default_port']})" />
                  {esc_html(meta['label'])}
                </span>
                <span class="mono" style="font-size:11.5px;font-weight:600;color:{status_cls};white-space:nowrap;">{esc_html(status_txt)}</span>
              </div>
              <div style="font-size:12.5px;color:#64748b;line-height:1.45;">{esc_html(meta['description'])}</div>
            </label>
            """
        )

    is_net = form_cfg["engine"] != "sqlite"
    pw_display = "••••••••" if form_cfg.get("password") else ""
    cur_port = form_cfg.get("port") or SUPPORTED_DATABASES[form_cfg["engine"]]["default_port"] or 3306

    missing_count = sum(1 for ek in SUPPORTED_DATABASES if not is_driver_available(ek))
    driver_banner = f"""
    <div id="ws-driver-banner" style="background:#f8fafc;border:1px solid {'#fecaca' if missing_count else '#cbd5e1'};border-radius:8px;padding:12px 16px;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div>
        <div style="font-weight:700;font-size:13.5px;color:#0f172a;display:flex;align-items:center;gap:6px;">
          <span style="color:{'#b91c1c' if missing_count else '#15803d'};font-size:16px;">{'⚠' if missing_count else '✓'}</span>
          <span>{'Driver Resolution Required' if missing_count else 'All 6 Database Drivers Active: SQLite · PyMySQL · pg8000 · pytds · oracledb'}</span>
        </div>
        <div class="ws-muted" style="font-size:12px;margin-top:2px;">
          {'Click the button to install all missing database drivers automatically.' if missing_count else 'Zero missing drivers. Connect directly to MySQL, MariaDB, PostgreSQL, Microsoft SQL Server, Oracle, or SQLite.'}
        </div>
      </div>
      <button type="button" class="ws-btn ws-btn-sm" id="ws-install-drivers-btn" onclick="wsInstallAllDrivers(this)" style="background:#0f172a;color:#fff;border-color:#0f172a;font-weight:600;">
        {'Install All Missing Drivers' if missing_count else 'Re-verify Drivers'}
      </button>
    </div>
    """

    return f"""
    {driver_banner}

    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(265px,1fr));gap:12px;margin-bottom:18px;">
      {''.join(cards)}
    </div>

    <div style="border-top:1px solid #e2e8f0;padding-top:16px;">
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;">
        <div class="ws-field" id="ws-field-sqlite" style="display:{'none' if is_net else 'block'};grid-column:span 2;">
          <label class="ws-label" for="ws_sqlite_path">SQLite Database File Path</label>
          <input id="ws_sqlite_path" class="ws-input mono" type="text" name="sqlite_path" value="{esc_attr(str(form_cfg.get('sqlite_path', 'ws-content/workshop.db')))}" />
        </div>

        <div class="ws-field ws-net-field" style="display:{'block' if is_net else 'none'};">
          <label class="ws-label" for="ws_db_host">Host / Endpoint</label>
          <input id="ws_db_host" class="ws-input mono" type="text" name="host" value="{esc_attr(str(form_cfg.get('host', '127.0.0.1')))}" placeholder="127.0.0.1" />
        </div>
        <div class="ws-field ws-net-field" style="display:{'block' if is_net else 'none'};">
          <label class="ws-label" for="ws_db_port">Port</label>
          <input id="ws_db_port" class="ws-input mono tabular-nums" type="number" name="port" value="{esc_attr(str(cur_port))}" />
        </div>
        <div class="ws-field ws-net-field" style="display:{'block' if is_net else 'none'};">
          <label class="ws-label" for="ws_db_name">Database Name / Service Name</label>
          <input id="ws_db_name" class="ws-input mono" type="text" name="database" value="{esc_attr(str(form_cfg.get('database', 'workshop')))}" placeholder="workshop" />
        </div>
        <div class="ws-field ws-net-field" style="display:{'block' if is_net else 'none'};">
          <label class="ws-label" for="ws_db_user">Username</label>
          <input id="ws_db_user" class="ws-input mono" type="text" name="user" value="{esc_attr(str(form_cfg.get('user', '')))}" placeholder="root" />
        </div>
        <div class="ws-field ws-net-field" style="display:{'block' if is_net else 'none'};">
          <label class="ws-label" for="ws_db_password">Password</label>
          <input id="ws_db_password" class="ws-input mono" type="password" name="password" value="{esc_attr(pw_display)}" autocomplete="new-password" />
        </div>
        <div class="ws-field">
          <label class="ws-label" for="ws_db_prefix">Table Prefix</label>
          <div style="display:flex;gap:6px;">
            <input id="ws_db_prefix" class="ws-input mono" type="text" name="prefix" value="{esc_attr(str(form_cfg.get('prefix', 'ws_')))}" style="flex:1;" />
            <button type="button" class="ws-btn ws-btn-sm" onclick="document.getElementById('ws_db_prefix').value='wp_'">wp_</button>
            <button type="button" class="ws-btn ws-btn-sm" onclick="document.getElementById('ws_db_prefix').value='ws_'">ws_</button>
          </div>
          <div class="ws-muted" style="font-size:12px;margin-top:4px;">WordPress standard: <code>wp_</code> or Workshop default: <code>ws_</code></div>
        </div>
      </div>

      <label class="ws-net-field" style="display:{'inline-flex' if is_net else 'none'};align-items:center;gap:8px;margin-top:6px;font-size:13.5px;font-weight:500;">
        <input type="checkbox" name="ssl" value="1" {'checked' if form_cfg.get('ssl') else ''} />
        Enforce encrypted SSL / TLS transport (recommended for Cloud SQL, Supabase, RDS, Azure)
      </label>

      {'''
      <div style="margin-top:12px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
        <button type="button" class="ws-btn" onclick="wsAjaxTestConnection(this)">Test Connection (Live Check)</button>
        <span id="ws-ajax-test-status" style="font-size:13px;font-weight:600;"></span>
      </div>
      ''' if show_test_btn else ''}
    </div>

    <script>
      function wsSelectDbEngine(engine, defaultPort) {{
        var isNet = engine !== 'sqlite';
        var sq = document.getElementById('ws-field-sqlite');
        if (sq) sq.style.display = isNet ? 'none' : 'block';
        var els = document.querySelectorAll('.ws-net-field');
        for (var i = 0; i < els.length; i++) {{
          els[i].style.display = isNet ? (els[i].tagName === 'LABEL' ? 'inline-flex' : 'block') : 'none';
        }}
        var portInput = document.getElementById('ws_db_port');
        if (portInput && defaultPort > 0) portInput.value = defaultPort;
        var cards = document.querySelectorAll('.ws-db-card');
        for (var j = 0; j < cards.length; j++) {{
          var active = cards[j].getAttribute('data-engine') === engine;
          cards[j].style.borderColor = active ? '#0f172a' : '#e2e8f0';
          cards[j].style.backgroundColor = active ? '#f8fafc' : '#ffffff';
        }}
      }}

      function wsAjaxTestConnection(btn) {{
        var form = btn.closest('form');
        if (!form) return;
        var statusEl = document.getElementById('ws-ajax-test-status');
        statusEl.style.color = '#475569';
        statusEl.textContent = 'Testing handshake...';
        var fd = new FormData(form);
        fd.set('action', 'test');
        fetch('/ws-admin/setup-config?format=json', {{
          method: 'POST',
          body: new URLSearchParams(fd),
          credentials: 'same-origin'
        }})
        .then(function(r) {{ return r.json(); }})
        .then(function(d) {{
          statusEl.style.color = d.ok ? '#15803d' : '#b91c1c';
          statusEl.textContent = (d.ok ? 'Connected: ' : 'Failed: ') + (d.message || '');
        }})
        .catch(function(err) {{
          statusEl.style.color = '#b91c1c';
          statusEl.textContent = 'Request failed: ' + err;
        }});
      }}

      function wsInstallAllDrivers(btn) {{
        var origText = btn ? btn.textContent : '';
        if (btn) {{
          btn.disabled = true;
          btn.textContent = 'Installing drivers...';
        }}
        var params = new URLSearchParams();
        params.set('action', 'install_drivers');
        fetch('/ws-admin/setup-config?format=json', {{
          method: 'POST',
          body: params,
          credentials: 'same-origin'
        }})
        .then(function(r) {{ return r.json(); }})
        .then(function(d) {{
          if (btn) {{
            btn.disabled = false;
            btn.textContent = d.ok ? 'All Drivers Ready' : origText;
          }}
          var banner = document.getElementById('ws-driver-banner');
          if (banner && d.message) {{
            var sub = banner.querySelector('.ws-muted');
            if (sub) sub.textContent = d.message;
          }}
          if (d.ok) {{
            setTimeout(function() {{ window.location.reload(); }}, 450);
          }}
        }})
        .catch(function(err) {{
          if (btn) {{
            btn.disabled = false;
            btn.textContent = origText;
          }}
        }});
      }}
    </script>
    """


def handle_setup_config(
    method: str = "GET",
    query: dict[str, str] | None = None,
    form: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
    current_user: dict[str, Any] | None = None,
) -> tuple[int, str, str, dict[str, str]]:
    query = query or {}
    form = form or {}
    installed = is_site_installed()
    want_json = query.get("format") == "json"

    # Security gate: once Workshop is installed, only logged-in administrators may inspect or alter DB connections
    if installed:
        if not current_user:
            if want_json:
                return 401, "application/json; charset=utf-8", json.dumps({"ok": False, "message": "Authentication required."}), {}
            return 302, "text/html", "", {"Location": f"/ws-login?redirect_to={quote('/ws-admin/setup-config')}"}
        if current_user.get("user_role") != "administrator":
            if want_json:
                return 403, "application/json; charset=utf-8", json.dumps({"ok": False, "message": "Administrator privileges required."}), {}
            return 403, "text/html; charset=utf-8", render_admin_shell(
                "Access Denied", "settings", "<div class='ws-card'><p>Administrator role required to configure databases.</p></div>",
                current_user, "", "Forbidden"
            ), {}

    active_cfg = ws_config.get_db_config(mask_password=False)
    form_cfg = dict(active_cfg)
    notice = ""
    error = ""
    test_result = ""
    sql_preview = ""

    if method == "POST":
        action = str(form.get("action", "test"))
        try:
            form_cfg = parse_cfg_from_form(form, active_cfg)
        except Exception as exc:
            error = str(exc)

        if want_json and action == "install_drivers":
            ok, msg = install_all_database_drivers()
            ready_map = {ek: is_driver_available(ek) for ek in SUPPORTED_DATABASES}
            return 200 if ok else 500, "application/json; charset=utf-8", json.dumps({"ok": ok, "message": msg, "drivers": ready_map}), {}

        if want_json and action == "test":
            if error:
                return 400, "application/json; charset=utf-8", json.dumps({"ok": False, "message": error}), {}
            ok, msg = test_database_connection(form_cfg)
            return 200, "application/json; charset=utf-8", json.dumps({"ok": ok, "message": msg, "engine": form_cfg["engine"]}), {}

        if action == "install_drivers":
            ok, msg = install_all_database_drivers()
            if ok:
                notice = msg
            else:
                error = msg

        if not error and action == "test":
            ok, msg = test_database_connection(form_cfg)
            if ok:
                notice = msg
                test_result = msg
            else:
                error = msg

        elif not error and action == "save_profile" and installed:
            label = str(form.get("profile_label") or "").strip()
            pid = save_db_profile(label, form_cfg)
            notice = f"Saved connection profile '{label or form_cfg['engine'].upper()}' (ID: {pid})."

        elif not error and action == "delete_profile" and installed:
            delete_db_profile(str(form.get("profile_id") or ""))
            notice = "Connection profile removed."

        elif not error and action == "activate_profile" and installed:
            prof = get_profile_with_secret(str(form.get("profile_id") or ""))
            if not prof:
                error = "Profile not found."
            else:
                ok, msg = test_database_connection(prof)
                if not ok:
                    error = f"Profile connection failed: {msg}"
                else:
                    ws_config.save_db_config(prof)
                    reset_connections()
                    init_schema()
                    active_cfg = ws_config.get_db_config(mask_password=False)
                    form_cfg = dict(active_cfg)
                    notice = f"Switched active database to saved profile '{prof['label']}'."

        elif not error and action == "preview_sql":
            stmts = get_schema_statements(form_cfg["engine"], form_cfg["prefix"])
            sql_preview = ";\n\n".join(s.strip() for s in stmts) + ";"
            notice = f"Generated {len(stmts)} WordPress-matched DDL statements for {SUPPORTED_DATABASES[form_cfg['engine']]['label']}."

        elif not error and action == "download_sql":
            stmts = get_schema_statements(form_cfg["engine"], form_cfg["prefix"])
            sql_text = (
                f"-- Workshop CMS Schema ({SUPPORTED_DATABASES[form_cfg['engine']]['label']})\n"
                f"-- WordPress 6.x Core Table Parity | Prefix: {form_cfg['prefix']}\n\n"
                + ";\n\n".join(s.strip() for s in stmts)
                + ";\n"
            )
            fname = f"workshop-schema-{form_cfg['engine']}-{form_cfg['prefix'].rstrip('_')}.sql"
            return 200, "application/sql; charset=utf-8", sql_text, {"Content-Disposition": f'attachment; filename="{fname}"'}

        elif not error and action in ("activate", "migrate_and_activate"):
            ok, msg = test_database_connection(form_cfg)
            if not ok:
                error = f"Cannot switch database until connection succeeds: {msg}"
            else:
                try:
                    migrated_msg = ""
                    if action == "migrate_and_activate" and installed:
                        res = migrate_database(form_cfg)
                        migrated_msg = (
                            f" Migrated {res['copied_tables']} tables ({res['copied_rows']} rows) to "
                            f"{res['target_engine'].upper()}."
                        )
                    ws_config.save_db_config(form_cfg)
                    reset_connections()
                    init_schema()
                    active_cfg = ws_config.get_db_config(mask_password=False)
                    notice = f"Active database switched to {SUPPORTED_DATABASES[form_cfg['engine']]['label']}.{migrated_msg}"
                except Exception as exc:
                    error = f"Database activation failed: {exc}"

    parity = audit_wordpress_parity() if installed else None
    profiles = list_db_profiles() if installed else []

    status_strip = ""
    if parity:
        status_strip = f"""
        <div class="ws-card" style="margin-bottom:18px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
          <div style="font-size:13.5px;color:#334155;">
            <strong style="color:#0f172a;">Active Engine:</strong> <span class="mono">{esc_html(parity['engine_label'])}</span>
            &nbsp;·&nbsp;
            <strong style="color:#0f172a;">Prefix:</strong> <span class="mono">{esc_html(parity['prefix'])}</span>
            &nbsp;·&nbsp;
            <strong style="color:#0f172a;">WordPress Parity:</strong>
            <span class="tabular-nums" style="color:#15803d;font-weight:700;">{parity['matched_tables']}/{parity['total_tables']} Core Tables ({parity['parity_percent']}%)</span>
          </div>
          <div style="display:flex;gap:8px;">
            <a href="/ws-admin/database" class="ws-btn ws-btn-sm">Database Manager</a>
            <a href="/ws-admin/install" class="ws-btn ws-btn-sm">Installer Status</a>
          </div>
        </div>
        """

    profiles_card = ""
    if installed:
        prof_rows = ""
        for pr in profiles:
            target = pr["sqlite_path"] if pr["engine"] == "sqlite" else f"{pr['host']}:{pr['port']}/{pr['database']}"
            prof_rows += f"""
            <tr>
              <td style="font-weight:600;">{esc_html(pr['label'])}</td>
              <td class="mono">{esc_html(pr['engine'].upper())}</td>
              <td class="mono">{esc_html(target)}</td>
              <td class="mono">{esc_html(pr['prefix'])}</td>
              <td style="text-align:right;white-space:nowrap;">
                <form method="post" action="/ws-admin/setup-config" style="display:inline-flex;gap:6px;margin:0;">
                  <input type="hidden" name="profile_id" value="{esc_attr(pr['id'])}" />
                  <button type="submit" name="action" value="activate_profile" class="ws-btn ws-btn-sm ws-btn-primary">Connect</button>
                  <button type="submit" name="action" value="delete_profile" class="ws-btn ws-btn-sm" style="color:#b91c1c;">Remove</button>
                </form>
              </td>
            </tr>
            """
        profiles_card = f"""
        <div class="ws-card" style="margin-bottom:18px;">
          <h3 class="ws-card-title">Saved Connection Profiles</h3>
          {f'<div class="ws-table-wrap"><table class="ws-table"><thead><tr><th>Profile</th><th>Engine</th><th>Target</th><th>Prefix</th><th style="text-align:right;">Actions</th></tr></thead><tbody>{prof_rows}</tbody></table></div>' if prof_rows else '<p class="ws-muted" style="margin:0;">No saved profiles yet. Configure a connection below and click Save Connection Profile.</p>'}
        </div>
        """

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Database Setup &amp; Multi-Engine Connection</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Configure SQLite, MySQL, MariaDB, PostgreSQL, SQL Server, or Oracle Database with 100% WordPress schema compatibility.</p>
      </div>
      {'<a href="/ws-admin/install" class="ws-btn ws-btn-primary">Continue to 5-Minute Installer →</a>' if not installed else '<a href="/ws-admin/database" class="ws-btn">Open Database Manager</a>'}
    </div>

    {f'<div class="ws-notice ws-notice-success">{esc_html(notice)}</div>' if (not current_user and notice) else ''}
    {f'<div class="ws-notice ws-notice-error">{esc_html(error)}</div>' if (not current_user and error) else ''}
    {status_strip}
    {profiles_card}

    <form method="post" action="/ws-admin/setup-config">
      <div class="ws-card" style="margin-bottom:18px;">
        <h3 class="ws-card-title">Select Database Engine &amp; Connection Credentials</h3>
        {render_engine_selector_fields(form_cfg, show_test_btn=True)}

        <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:18px;padding-top:16px;border-top:1px solid #e2e8f0;align-items:center;">
          <button type="submit" name="action" value="activate" class="ws-btn ws-btn-primary">Save Config &amp; Initialize Schema</button>
          {'<button type="submit" name="action" value="migrate_and_activate" class="ws-btn ws-btn-dark">Migrate All Current Data &amp; Switch</button>' if installed else ''}
          <button type="submit" name="action" value="preview_sql" class="ws-btn">Preview Dialect SQL</button>
          <button type="submit" name="action" value="download_sql" class="ws-btn">Download .SQL Schema</button>
          {'''
          <div style="margin-left:auto;display:flex;gap:6px;align-items:center;">
            <input class="ws-input" type="text" name="profile_label" placeholder="Profile name (e.g. Prod MySQL)" style="width:200px;" />
            <button type="submit" name="action" value="save_profile" class="ws-btn">Save Profile</button>
          </div>
          ''' if installed else ''}
        </div>
        {f'<div style="margin-top:12px;padding:10px 12px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:6px;color:#166534;font-weight:600;">{esc_html(test_result)}</div>' if test_result else ''}
      </div>
    </form>

    {f'<div class="ws-card"><h3 class="ws-card-title">Generated Dialect DDL ({esc_html(form_cfg["engine"].upper())})</h3><textarea class="ws-textarea mono" rows="16" readonly style="font-size:12px;">{esc_html(sql_preview)}</textarea></div>' if sql_preview else ''}
    """

    if current_user:
        return 200, "text/html; charset=utf-8", render_admin_shell(
            "Database Setup", "settings", body, current_user, notice, error, active_submenu="setup-config"
        ), {}

    standalone = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Database Setup — Workshop CMS</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet" />
  <style>
    body {{ font-family: 'DM Sans', system-ui, -apple-system, sans-serif; background:#f8fafc; color:#0f172a; margin:0; padding:36px 20px; }}
    .wrap {{ max-width:980px; margin:0 auto; }}
    .ws-page-header {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:20px; }}
    .ws-page-title {{ margin:0; font-family:'Plus Jakarta Sans',sans-serif; font-size:24px; font-weight:700; letter-spacing:-0.02em; }}
    .ws-card {{ background:#fff; border:1px solid #e2e8f0; border-radius:10px; padding:22px; }}
    .ws-card-title {{ margin:0 0 14px; font-family:'Plus Jakarta Sans',sans-serif; font-size:16px; font-weight:700; }}
    .ws-field {{ margin-bottom:10px; }}
    .ws-label {{ display:block; font-weight:600; font-size:13px; margin-bottom:5px; color:#334155; }}
    .ws-input, .ws-textarea {{ width:100%; padding:8px 11px; border:1px solid #cbd5e1; border-radius:6px; font-size:13.5px; box-sizing:border-box; }}
    .mono {{ font-family: 'JetBrains Mono', ui-monospace, monospace; }}
    .tabular-nums {{ font-variant-numeric: tabular-nums; }}
    .ws-btn {{ display:inline-block; padding:8px 15px; border:1px solid #cbd5e1; background:#fff; color:#0f172a; border-radius:6px; font-weight:600; font-size:13px; text-decoration:none; cursor:pointer; white-space:nowrap; }}
    .ws-btn-sm {{ padding:5px 10px; font-size:12px; }}
    .ws-btn-primary {{ background:#0f172a; border-color:#0f172a; color:#fff; }}
    .ws-btn-dark {{ background:#0284c7; border-color:#0284c7; color:#fff; }}
    .ws-notice {{ padding:12px 14px; border-radius:8px; margin-bottom:14px; font-weight:600; }}
    .ws-notice-success {{ background:#f0fdf4; border:1px solid #bbf7d0; color:#166534; }}
    .ws-notice-error {{ background:#fef2f2; border:1px solid #fecaca; color:#991b1b; }}
    .ws-muted {{ color:#64748b; font-size:13px; }}
  </style>
</head>
<body><div class="wrap">{body}</div></body></html>"""
    return 200, "text/html; charset=utf-8", standalone, {}
