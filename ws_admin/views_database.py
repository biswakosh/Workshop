"""
Workshop Enterprise Database Manager (`ws_admin/views_database.py`).
Provides WordPress 12-Table Schema Parity Audit, Live Table & Row Browser/Editor,
Structure & Index Inspector, Visual Schema Builder, Interactive SQL Console with History,
Saved Connection Profiles, and Cross-Dialect .SQL Export/Import.
"""

from typing import Any

from urllib.parse import quote

import ws_config
from ws_admin.icons import db_engine_icon, ui_icon
from ws_admin.templates import render_admin_shell
from ws_includes.db import get_option, init_schema, reset_connections, update_option
from ws_includes.db_dialects import SUPPORTED_DATABASES, is_driver_available, test_database_connection
from ws_includes.db_manager import (
    add_table_column,
    audit_wordpress_parity,
    browse_table,
    create_custom_table,
    delete_table_row,
    drop_custom_table,
    execute_admin_sql,
    export_sql_dump,
    get_database_stats,
    get_profile_with_secret,
    get_table_indexes,
    get_table_row,
    import_sql_dump,
    insert_table_row,
    list_db_profiles,
    list_tables_with_counts,
    update_table_row,
)
from ws_includes.formatting import esc_attr, esc_html, esc_url
from ws_includes.project_db import (
    browse_project_table,
    create_project_database,
    create_project_table,
    delete_project_database,
    delete_project_row,
    drop_project_table,
    execute_project_sql,
    export_project_sql,
    insert_project_row,
    list_all_project_targets,
    list_project_databases,
    list_project_tables,
    resolve_project_db_id,
)


def handle_database_manager(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, dict[str, Any]],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    tab = str(query.get("tab") or form.get("tab") or "overview")
    ctx = str(query.get("ctx") or form.get("ctx") or "").strip()
    if ctx not in ("studio", "public-html"):
        ctx = ""
    ctx_qs = f"&ctx={quote(ctx)}" if ctx else ""
    notice = ""
    error = ""
    sql_results: list[dict[str, Any]] = []
    sql_input = str(form.get("sql_query") or "")

    proj_sql_results: list[dict[str, Any]] = []
    proj_sql_input = str(form.get("proj_sql_query") or "")
    selected_proj_db = str(query.get("proj_db") or form.get("proj_db") or "")

    if query.get("export_proj_db"):
        _, exp_path, exp_rel = resolve_project_db_id(query["export_proj_db"])
        if exp_path:
            try:
                dump_txt = export_project_sql(exp_path)
                safe_fname = exp_rel.replace("/", "_").rsplit(".", 1)[0] + ".sql"
                return 200, "application/sql; charset=utf-8", dump_txt, {
                    "Content-Disposition": f'attachment; filename="{safe_fname}"'
                }
            except Exception as exc:
                tab = "projects"
                error = f"Export failed: {exc}"

    if query.get("sync_schema") == "1":
        init_schema()
        notice = "Synchronized all WordPress Core (12 tables) & Workshop Enterprise tables."

    if method == "POST":
        action = str(form.get("action", ""))
        if action == "sync_schema":
            try:
                init_schema()
                notice = "WordPress core schema parity verified and synchronized."
            except Exception as exc:
                error = f"Schema sync failed: {exc}"

        elif action == "activate_profile":
            prof = get_profile_with_secret(str(form.get("profile_id") or ""))
            if not prof:
                error = "Saved connection profile not found."
            else:
                ok, msg = test_database_connection(prof)
                if not ok:
                    error = f"Connection failed: {msg}"
                else:
                    ws_config.save_db_config(prof)
                    reset_connections()
                    init_schema()
                    notice = f"Switched active database to '{prof['label']}'."

        elif action == "run_sql":
            tab = "sql"
            if sql_input.strip():
                try:
                    sql_results = execute_admin_sql(sql_input)
                    history = get_option("ws_db_sql_history", [])
                    if not isinstance(history, list):
                        history = []
                    cleaned_q = sql_input.strip()
                    history = [cleaned_q] + [h for h in history if h != cleaned_q]
                    update_option("ws_db_sql_history", history[:12])
                    notice = f"Executed {len(sql_results)} SQL statement(s)."
                except Exception as exc:
                    error = f"SQL Error: {exc}"
            else:
                error = "Please enter an SQL query."

        elif action == "insert_row":
            tab = "tables"
            tbl = str(form.get("table", ""))
            col_vals: dict[str, str] = {}
            for k, v in form.items():
                if k.startswith("col__"):
                    col_vals[k[5:]] = str(v)
            try:
                rid = insert_table_row(tbl, col_vals)
                notice = f"Inserted new row into '{tbl}' (ID: {rid})."
            except Exception as exc:
                error = f"Insert failed: {exc}"

        elif action == "update_row":
            tab = "tables"
            tbl = str(form.get("table", ""))
            pk_col = str(form.get("pk_col", ""))
            pk_val = str(form.get("pk_val", ""))
            col_vals = {}
            for k, v in form.items():
                if k.startswith("edit__"):
                    col_vals[k[6:]] = str(v)
            try:
                cnt = update_table_row(tbl, pk_col, pk_val, col_vals)
                notice = f"Updated {cnt} row(s) in '{tbl}'."
            except Exception as exc:
                error = f"Update failed: {exc}"

        elif action == "delete_row":
            tab = "tables"
            tbl = str(form.get("table", ""))
            pk_col = str(form.get("pk_col", ""))
            pk_val = str(form.get("pk_val", ""))
            try:
                cnt = delete_table_row(tbl, pk_col, pk_val)
                notice = f"Deleted {cnt} row(s) from '{tbl}'."
            except Exception as exc:
                error = f"Delete failed: {exc}"

        elif action == "add_column":
            tab = "tables"
            tbl = str(form.get("table", ""))
            cname = str(form.get("col_name", ""))
            ctype = str(form.get("col_type", "TEXT"))
            try:
                add_table_column(tbl, cname, ctype)
                notice = f"Added column '{cname}' ({ctype}) to '{tbl}'."
            except Exception as exc:
                error = f"Add column failed: {exc}"

        elif action == "drop_table":
            tab = "tables"
            tbl = str(form.get("table", ""))
            try:
                drop_custom_table(tbl)
                notice = f"Dropped custom table '{tbl}'."
            except Exception as exc:
                error = f"Drop table failed: {exc}"

        elif action == "create_table":
            tab = "schema"
            raw_tbl = str(form.get("new_table_name", ""))
            col_names = form.get("col_names", [])
            col_types = form.get("col_types", [])
            if isinstance(col_names, str):
                col_names = [col_names]
            if isinstance(col_types, str):
                col_types = [col_types]
            cols_spec = [
                {"name": str(n), "type": str(col_types[i]) if i < len(col_types) else "TEXT"}
                for i, n in enumerate(col_names)
                if str(n).strip()
            ]
            try:
                created_name = create_custom_table(raw_tbl, cols_spec)
                notice = f"Created table '{created_name}' successfully on {ws_config.WS_DB_ENGINE.upper()}."
            except Exception as exc:
                error = f"Create table failed: {exc}"

        elif action == "export_sql":
            target_dialect = str(form.get("target_dialect", "mysql"))
            export_prefix = str(form.get("export_prefix", "")).strip() or ws_config.WS_TABLE_PREFIX
            try:
                dump = export_sql_dump(target_dialect, export_prefix)
                fname = f"workshop-{target_dialect}-{export_prefix.rstrip('_')}.sql"
                return 200, "application/sql; charset=utf-8", dump, {"Content-Disposition": f'attachment; filename="{fname}"'}
            except Exception as exc:
                tab = "transfer"
                error = f"Export failed: {exc}"

        elif action == "import_sql":
            tab = "transfer"
            remap_wp = bool(form.get("remap_wp_prefix"))
            raw_sql = ""
            if "sql_file" in files and files["sql_file"].get("data"):
                raw_sql = files["sql_file"]["data"].decode("utf-8", errors="replace")
            elif form.get("sql_dump_text"):
                raw_sql = str(form.get("sql_dump_text"))
            if not raw_sql.strip():
                error = "Upload a .sql file or paste SQL statements to import."
            else:
                res = import_sql_dump(raw_sql, remap_wp_prefix=remap_wp)
                notice = f"Imported SQL dump: {res['executed']} statement(s) executed, {res['skipped']} skipped."
                if res["errors"]:
                    error = "Some statements failed: " + " | ".join(res["errors"])

        elif action == "create_project_db":
            tab = "projects"
            ok_p, msg_p, new_db_id = create_project_database(
                str(form.get("target_project", "")),
                db_engine=str(form.get("db_engine", "sqlite")),
                db_filename=str(form.get("db_filename", "app.db")),
                initial_table=str(form.get("initial_table", "app_items")),
                store_hidden=bool(form.get("store_hidden")),
                ext_host=str(form.get("ext_host", "127.0.0.1")),
                ext_port=str(form.get("ext_port", "")),
                ext_db_name=str(form.get("ext_db_name", "")),
                ext_user=str(form.get("ext_user", "")),
                ext_password=str(form.get("ext_password", "")),
                test_remote=bool(form.get("test_remote")),
            )
            if ok_p:
                notice = msg_p
                if new_db_id and not new_db_id.endswith("|@env"):
                    selected_proj_db = new_db_id
            else:
                error = msg_p

        elif action == "delete_project_db":
            tab = "projects"
            del_id = str(form.get("proj_db", ""))
            ok_d, msg_d = delete_project_database(del_id)
            if ok_d:
                notice = msg_d
                if selected_proj_db == del_id:
                    selected_proj_db = ""
            else:
                error = msg_d

        elif action == "proj_create_table":
            tab = "projects"
            _, db_p, _ = resolve_project_db_id(selected_proj_db)
            if not db_p:
                error = "Project SQLite database not found."
            else:
                raw_t = str(form.get("proj_table_name", ""))
                c_names = form.get("col_names", [])
                c_types = form.get("col_types", [])
                if isinstance(c_names, str):
                    c_names = [c_names]
                if isinstance(c_types, str):
                    c_types = [c_types]
                cols_spec = [
                    {"name": str(n), "type": str(c_types[i]) if i < len(c_types) else "TEXT"}
                    for i, n in enumerate(c_names)
                    if str(n).strip()
                ]
                try:
                    created = create_project_table(db_p, raw_t, cols_spec)
                    notice = f"Created table '{created}' inside project database."
                except Exception as exc:
                    error = f"Create table failed: {exc}"

        elif action == "proj_drop_table":
            tab = "projects"
            _, db_p, _ = resolve_project_db_id(selected_proj_db)
            tbl = str(form.get("proj_table", ""))
            if not db_p:
                error = "Project database not found."
            else:
                try:
                    drop_project_table(db_p, tbl)
                    notice = f"Dropped table '{tbl}'."
                except Exception as exc:
                    error = f"Drop table failed: {exc}"

        elif action == "proj_insert_row":
            tab = "projects"
            _, db_p, _ = resolve_project_db_id(selected_proj_db)
            tbl = str(form.get("proj_table", ""))
            if not db_p:
                error = "Project database not found."
            else:
                col_vals = {k[6:]: str(v) for k, v in form.items() if k.startswith("pcol__")}
                try:
                    rid = insert_project_row(db_p, tbl, col_vals)
                    notice = f"Inserted row #{rid} into '{tbl}'."
                except Exception as exc:
                    error = f"Insert row failed: {exc}"

        elif action == "proj_delete_row":
            tab = "projects"
            _, db_p, _ = resolve_project_db_id(selected_proj_db)
            tbl = str(form.get("proj_table", ""))
            pk_col = str(form.get("pk_col", ""))
            pk_val = str(form.get("pk_val", ""))
            if not db_p:
                error = "Project database not found."
            else:
                try:
                    cnt = delete_project_row(db_p, tbl, pk_col, pk_val)
                    notice = f"Deleted {cnt} row(s) from '{tbl}'."
                except Exception as exc:
                    error = f"Delete row failed: {exc}"

        elif action == "run_proj_sql":
            tab = "projects"
            _, db_p, _ = resolve_project_db_id(selected_proj_db)
            if not db_p:
                error = "Project database not found."
            elif not proj_sql_input.strip():
                error = "Enter an SQL query to run against this project database."
            else:
                try:
                    proj_sql_results = execute_project_sql(db_p, proj_sql_input)
                    notice = f"Executed {len(proj_sql_results)} SQL statement(s) on project DB."
                except Exception as exc:
                    error = f"Project SQL error: {exc}"

    parity = audit_wordpress_parity()
    stats = get_database_stats()
    tables = list_tables_with_counts()
    proj_dbs = list_project_databases()
    active_cfg = ws_config.get_db_config(mask_password=True)
    p = ws_config.WS_TABLE_PREFIX

    tabs_bar = f"""
    <div class="ws-tabs" style="margin-bottom:18px;display:flex;gap:4px;flex-wrap:wrap;">
      <a href="/ws-admin/database?tab=overview" class="ws-tab {'is-active' if tab == 'overview' else ''}" style="white-space:nowrap;">{ui_icon('dashboard', 14)} Overview &amp; WP Parity</a>
      <a href="/ws-admin/database?tab=tables" class="ws-tab {'is-active' if tab == 'tables' else ''}" style="white-space:nowrap;">{ui_icon('layers', 14)} Tables &amp; Browser (<span class="tabular-nums">{len(tables)}</span>)</a>
      <a href="/ws-admin/database?tab=projects" class="ws-tab {'is-active' if tab == 'projects' else ''}" style="white-space:nowrap;">{ui_icon('database', 14)} Project Databases (<span class="tabular-nums">{len(proj_dbs)}</span>)</a>
      <a href="/ws-admin/database?tab=schema" class="ws-tab {'is-active' if tab == 'schema' else ''}" style="white-space:nowrap;">{ui_icon('sliders', 14)} Schema Builder</a>
      <a href="/ws-admin/database?tab=sql" class="ws-tab {'is-active' if tab == 'sql' else ''}" style="white-space:nowrap;">{ui_icon('terminal', 14)} SQL Console</a>
      <a href="/ws-admin/database?tab=transfer" class="ws-tab {'is-active' if tab == 'transfer' else ''}" style="white-space:nowrap;">{ui_icon('download', 14)} Export / Import SQL</a>
    </div>
    """

    content = ""

    if tab == "overview":
        short_names = {
            "sqlite": "SQLite",
            "mysql": "MySQL",
            "mariadb": "MariaDB",
            "postgresql": "PostgreSQL",
            "mssql": "SQL Server",
            "oracle": "Oracle",
        }
        engine_cards = ""
        for ek, meta in SUPPORTED_DATABASES.items():
            ok = is_driver_available(ek)
            is_cur = active_cfg["engine"] == ek
            if is_cur:
                status_html = f'<span class="ws-status-label ws-status-ok">{ui_icon("check", 12, "#15803d")} Active</span>'
                card_border = "border-color:#0284c7;background:linear-gradient(180deg,#ffffff 0%,#f0f9ff 100%);"
                btn_html = f'<a href="/ws-admin/database?tab=tables" class="ws-btn ws-btn-sm ws-btn-dark" style="width:100%;">Manage</a>'
            elif ok:
                status_html = f'<span class="ws-status-label ws-status-info">{ui_icon("server", 12, "#0369a1")} Connected / Ready</span>'
                card_border = ""
                btn_html = f'<a href="/ws-admin/setup-config?engine={esc_attr(ek)}" class="ws-btn ws-btn-sm" style="width:100%;">Configure</a>'
            else:
                status_html = f'<span class="ws-status-label ws-status-warn">{ui_icon("pause", 12, "#b45309")} Driver Missing</span>'
                card_border = ""
                btn_html = f'<a href="/ws-admin/setup-config?engine={esc_attr(ek)}" class="ws-btn ws-btn-sm" style="width:100%;">Configure</a>'
            port_lbl = f":{meta['default_port']}" if meta["default_port"] else "Local File"
            engine_cards += f"""
            <div class="ws-card" style="padding:14px;display:flex;flex-direction:column;justify-content:space-between;gap:10px;text-align:center;{card_border}">
              <div style="display:flex;flex-direction:column;align-items:center;gap:6px;">
                {db_engine_icon(ek, 38)}
                <div style="font-weight:700;font-size:14px;color:#0f172a;">{esc_html(short_names.get(ek, meta['label']))}</div>
                <div class="mono ws-muted" style="font-size:11px;">{esc_html(meta['driver'])} · {esc_html(port_lbl)}</div>
                {status_html}
              </div>
              {btn_html}
            </div>
            """

        parity_rows = ""
        for d in parity["details"]:
            ok = d["exists"] and not d["missing_columns"]
            status_txt = "Matched" if ok else f"Missing: {', '.join(d['missing_columns']) or 'Table'}"
            status_clr = "#15803d" if ok else "#b91c1c"
            parity_rows += f"""
            <tr style="height:38px;">
              <td class="mono" style="font-weight:600;">{esc_html(d['wp_table'])}</td>
              <td class="mono"><a href="/ws-admin/database?tab=tables&table={esc_attr(d['active_table'])}" style="color:#0284c7;text-decoration:none;">{esc_html(d['active_table'])}</a></td>
              <td class="tabular-nums mono">{d['matched_cols']} / {d['total_cols']}</td>
              <td style="color:{status_clr};font-weight:600;">{esc_html(status_txt)}</td>
            </tr>
            """

        profiles = list_db_profiles()
        prof_section = ""
        if profiles:
            p_rows = ""
            for pr in profiles:
                tgt = pr["sqlite_path"] if pr["engine"] == "sqlite" else f"{pr['host']}:{pr['port']}/{pr['database']}"
                p_rows += f"""
                <tr style="height:38px;">
                  <td style="font-weight:600;">{esc_html(pr['label'])}</td>
                  <td class="mono">{esc_html(pr['engine'].upper())}</td>
                  <td class="mono">{esc_html(tgt)}</td>
                  <td class="mono">{esc_html(pr['prefix'])}</td>
                  <td style="text-align:right;">
                    <form method="post" action="/ws-admin/database?tab=overview" style="margin:0;">
                      <input type="hidden" name="action" value="activate_profile" />
                      <input type="hidden" name="profile_id" value="{esc_attr(pr['id'])}" />
                      <button type="submit" class="ws-btn ws-btn-sm">Connect</button>
                    </form>
                  </td>
                </tr>
                """
            prof_section = f"""
            <div class="ws-card" style="margin-bottom:18px;">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                <h3 class="ws-card-title" style="margin:0;">Saved Database Profiles</h3>
                <a href="/ws-admin/setup-config" class="ws-btn ws-btn-sm">Manage Profiles</a>
              </div>
              <div class="ws-table-wrap"><table class="ws-table"><thead><tr><th>Name</th><th>Engine</th><th>Target</th><th>Prefix</th><th style="text-align:right;">Switch</th></tr></thead><tbody>{p_rows}</tbody></table></div>
            </div>
            """

        conn_target = active_cfg["sqlite_path"] if active_cfg["engine"] == "sqlite" else f"{active_cfg['host']}:{active_cfg['port']}/{active_cfg['database']}"
        content = f"""
        <div class="ws-card" style="margin-bottom:18px;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
            <div>
              <h3 class="ws-card-title" style="margin:0;">{ui_icon('database', 16, '#0284c7')} Database Engine Selector</h3>
              <p class="ws-muted" style="margin:3px 0 0;font-size:12.5px;">Select or manage your active database engine across SQLite, MySQL, MariaDB, PostgreSQL, SQL Server &amp; Oracle.</p>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <a href="/ws-admin/setup-config" class="ws-btn ws-btn-primary ws-btn-sm">{ui_icon('sliders', 13)} Connect / Migrate Database</a>
              <form method="post" action="/ws-admin/database?tab=overview" style="display:inline;margin:0;">
                <input type="hidden" name="action" value="sync_schema" />
                <button type="submit" class="ws-btn ws-btn-sm">{ui_icon('check', 13)} Sync WordPress Schema</button>
              </form>
              <a href="/ws-admin/maint/repair" class="ws-btn ws-btn-sm">{ui_icon('shield', 13)} Repair &amp; Optimize</a>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;">
            {engine_cards}
          </div>
        </div>

        <div class="ws-grid-4" style="margin-bottom:18px;">
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
            <div style="min-width:0;">
              <div class="ws-muted" style="font-size:12px;font-weight:600;">Active Engine</div>
              <div style="font-size:16px;font-weight:700;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc_html(parity['engine_label'])}</div>
              <div class="mono ws-muted" style="font-size:11.5px;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc_html(stats['server_version'])} · {esc_html(conn_target)}</div>
            </div>
            {db_engine_icon(active_cfg['engine'], 34)}
          </div>
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
            <div>
              <div class="ws-muted" style="font-size:12px;font-weight:600;">WordPress Parity</div>
              <div class="tabular-nums" style="font-size:24px;font-weight:800;color:#15803d;margin-top:4px;">{parity['parity_percent']}%</div>
              <div class="ws-muted tabular-nums" style="font-size:11.5px;">{parity['matched_tables']}/{parity['total_tables']} Tables · {parity['matched_columns']}/{parity['total_columns']} Cols</div>
            </div>
            <div class="ws-icon-box" style="background:#f0fdf4;color:#15803d;">{ui_icon('check', 20, '#15803d')}</div>
          </div>
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
            <div>
              <div class="ws-muted" style="font-size:12px;font-weight:600;">Prefix &amp; Footprint</div>
              <div class="mono" style="font-size:21px;font-weight:800;margin-top:4px;">{esc_html(p)}</div>
              <div class="ws-muted tabular-nums" style="font-size:11.5px;">Size: {esc_html(stats['storage_size'])}</div>
            </div>
            <div class="ws-icon-box" style="background:#eff6ff;color:#0284c7;">{ui_icon('layers', 20, '#0284c7')}</div>
          </div>
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
            <div>
              <div class="ws-muted" style="font-size:12px;font-weight:600;">Tables &amp; Rows</div>
              <div class="tabular-nums" style="font-size:24px;font-weight:800;margin-top:4px;">{stats['table_count']} <span style="font-size:13px;font-weight:500;color:#64748b;">tbl</span></div>
              <div class="ws-muted tabular-nums" style="font-size:11.5px;">{stats['total_rows']} total rows</div>
            </div>
            <div class="ws-icon-box" style="background:#f8fafc;color:#475569;">{ui_icon('database', 20, '#475569')}</div>
          </div>
        </div>

        {prof_section}

        <div class="ws-card">
          <h3 class="ws-card-title">{ui_icon('shield', 16, '#15803d')} WordPress 6.x Core Schema Parity Audit ({parity['matched_tables']}/{parity['total_tables']} Matched)</h3>
          <div class="ws-table-wrap">
            <table class="ws-table">
              <thead><tr><th>WordPress Table</th><th>Active Table</th><th>Columns Matched</th><th>Status</th></tr></thead>
              <tbody>{parity_rows}</tbody>
            </table>
          </div>
        </div>
        """

    elif tab == "tables":
        selected_tbl = str(query.get("table") or form.get("table") or (tables[0]["name"] if tables else ""))
        subview = str(query.get("view") or "data")
        search_q = str(query.get("s") or "")
        edit_pk_col = str(query.get("edit_pk_col") or "")
        edit_pk_val = str(query.get("edit_pk_val") or "")
        page = max(1, int(query.get("paged") or 1)) if str(query.get("paged") or "1").isdigit() else 1
        limit = 25
        offset = (page - 1) * limit

        table_list_html = ""
        for t in tables:
            is_sel = t["name"] == selected_tbl
            table_list_html += f"""
            <a href="/ws-admin/database?tab=tables&table={esc_attr(t['name'])}"
               class="ws-tbl-nav-item"
               data-tname="{esc_attr(t['name'].lower())}"
               style="display:flex;justify-content:space-between;align-items:center;padding:7px 10px;border-radius:6px;text-decoration:none;font-size:12.5px;margin-bottom:2px;
                      background:{'#0f172a' if is_sel else 'transparent'};color:{'#fff' if is_sel else '#1e293b'};font-weight:{'600' if is_sel else '500'};">
              <span class="mono" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc_html(t['name'])}</span>
              <span class="tabular-nums mono" style="font-size:11.5px;opacity:.8;margin-left:8px;">{t['rows']}</span>
            </a>
            """

        browser_html = "<p class='ws-muted'>No tables found.</p>"
        if selected_tbl:
            try:
                data = browse_table(selected_tbl, limit=limit, offset=offset, search=search_q)
                cols = data["columns"]
                pk_col = data["pk"]
                rows = data["rows"]
                total_rows = data["total"]
                sel_group = next((t["group"] for t in tables if t["name"] == selected_tbl), "Custom")

                # Edit row drawer if requested
                edit_panel_html = ""
                if edit_pk_col and edit_pk_val:
                    edit_row = get_table_row(selected_tbl, edit_pk_col, edit_pk_val)
                    if edit_row:
                        edit_inputs = ""
                        for c in cols:
                            cname = c["name"]
                            cur_val = "" if edit_row.get(cname) is None else str(edit_row.get(cname))
                            if cname == pk_col:
                                edit_inputs += f"""
                                <div class="ws-field">
                                  <label class="ws-label mono" style="font-size:12px;">{esc_html(cname)} (Primary Key)</label>
                                  <input class="ws-input mono" type="text" value="{esc_attr(cur_val)}" readonly style="background:#f1f5f9;" />
                                </div>
                                """
                            elif len(cur_val) > 100 or "\n" in cur_val:
                                edit_inputs += f"""
                                <div class="ws-field" style="grid-column:1 / -1;">
                                  <label class="ws-label mono" style="font-size:12px;">{esc_html(cname)}</label>
                                  <textarea class="ws-textarea mono" name="edit__{esc_attr(cname)}" rows="3" style="font-size:12.5px;">{esc_html(cur_val)}</textarea>
                                </div>
                                """
                            else:
                                edit_inputs += f"""
                                <div class="ws-field">
                                  <label class="ws-label mono" style="font-size:12px;">{esc_html(cname)}</label>
                                  <input class="ws-input mono" type="text" name="edit__{esc_attr(cname)}" value="{esc_attr(cur_val)}" />
                                </div>
                                """
                        edit_panel_html = f"""
                        <div style="margin-bottom:18px;padding:16px;border:1px solid #cbd5e1;border-radius:8px;background:#f8fafc;">
                          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                            <h4 style="margin:0;font-size:14px;">Editing Row <span class="mono">{esc_html(edit_pk_col)} = {esc_html(edit_pk_val)}</span></h4>
                            <a href="/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}" class="ws-btn ws-btn-sm">Cancel</a>
                          </div>
                          <form method="post" action="/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}">
                            <input type="hidden" name="action" value="update_row" />
                            <input type="hidden" name="table" value="{esc_attr(selected_tbl)}" />
                            <input type="hidden" name="pk_col" value="{esc_attr(edit_pk_col)}" />
                            <input type="hidden" name="pk_val" value="{esc_attr(edit_pk_val)}" />
                            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;">
                              {edit_inputs}
                            </div>
                            <button type="submit" class="ws-btn ws-btn-primary" style="margin-top:10px;">Save Row Changes</button>
                          </form>
                        </div>
                        """

                header_bar = f"""
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;padding-bottom:12px;border-bottom:1px solid #e2e8f0;">
                  <div>
                    <h3 class="ws-card-title mono" style="margin:0;">{esc_html(selected_tbl)}</h3>
                    <div class="ws-muted tabular-nums" style="font-size:12px;margin-top:2px;">{esc_html(sel_group)} · {total_rows} rows · {len(cols)} columns</div>
                  </div>
                  <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
                    <div style="display:flex;gap:4px;background:#f1f5f9;padding:3px;border-radius:6px;">
                      <a href="/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}&view=data" class="ws-btn ws-btn-sm" style="border:none;background:{'#fff' if subview == 'data' else 'transparent'};">Data Rows</a>
                      <a href="/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}&view=structure" class="ws-btn ws-btn-sm" style="border:none;background:{'#fff' if subview == 'structure' else 'transparent'};">Structure &amp; Indexes</a>
                    </div>
                    {f'''
                    <form method="get" action="/ws-admin/database" style="display:flex;gap:6px;margin:0;">
                      <input type="hidden" name="tab" value="tables" />
                      <input type="hidden" name="table" value="{esc_attr(selected_tbl)}" />
                      <input class="ws-input" type="search" name="s" value="{esc_attr(search_q)}" placeholder="Filter rows..." style="width:170px;" />
                      <button type="submit" class="ws-btn ws-btn-sm">Filter</button>
                    </form>
                    ''' if subview == 'data' else ''}
                  </div>
                </div>
                """

                if subview == "structure":
                    indexes = get_table_indexes(selected_tbl)
                    col_rows_html = "".join(
                        f"<tr style='height:38px;'><td class='mono' style='font-weight:600;'>{esc_html(c['name'])}</td><td class='mono'>{esc_html(c['type'])}</td><td>{'PRIMARY KEY' if c['pk'] else 'Standard'}</td><td>{'NOT NULL' if c['notnull'] else 'NULLABLE'}</td></tr>"
                        for c in cols
                    )
                    idx_rows_html = "".join(
                        f"<tr style='height:38px;'><td class='mono'>{esc_html(ix['name'])}</td><td>{'UNIQUE' if ix['unique'] else 'INDEX'}</td><td class='mono'>{esc_html(ix['columns'])}</td></tr>"
                        for ix in indexes
                    ) or "<tr><td colspan='3' class='ws-muted'>No secondary indexes defined.</td></tr>"

                    drop_section = ""
                    if sel_group == "Custom":
                        drop_section = f"""
                        <form method="post" action="/ws-admin/database?tab=tables" style="margin-top:16px;padding-top:14px;border-top:1px solid #e2e8f0;">
                          <input type="hidden" name="action" value="drop_table" />
                          <input type="hidden" name="table" value="{esc_attr(selected_tbl)}" />
                          <button type="submit" class="ws-btn ws-btn-sm" style="color:#b91c1c;border-color:#fecaca;">Drop Custom Table '{esc_html(selected_tbl)}'</button>
                        </form>
                        """

                    browser_html = f"""
                    {header_bar}
                    <h4 style="margin:0 0 8px;font-size:13.5px;">Columns</h4>
                    <div class="ws-table-wrap" style="margin-bottom:18px;">
                      <table class="ws-table"><thead><tr><th>Column Name</th><th>Data Type</th><th>Key</th><th>Nullability</th></tr></thead><tbody>{col_rows_html}</tbody></table>
                    </div>

                    <h4 style="margin:0 0 8px;font-size:13.5px;">Add Column to {esc_html(selected_tbl)}</h4>
                    <form method="post" action="/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}&view=structure" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:18px;align-items:center;">
                      <input type="hidden" name="action" value="add_column" />
                      <input type="hidden" name="table" value="{esc_attr(selected_tbl)}" />
                      <input class="ws-input mono" type="text" name="col_name" placeholder="new_column_name" style="width:210px;" required />
                      <select name="col_type" class="ws-select" style="width:150px;">
                        <option value="TEXT">TEXT</option>
                        <option value="VARCHAR">VARCHAR(255)</option>
                        <option value="INTEGER">INTEGER / BIGINT</option>
                        <option value="BOOLEAN">BOOLEAN</option>
                        <option value="DATETIME">DATETIME</option>
                      </select>
                      <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm">+ Add Column</button>
                    </form>

                    <h4 style="margin:0 0 8px;font-size:13.5px;">Indexes</h4>
                    <div class="ws-table-wrap">
                      <table class="ws-table"><thead><tr><th>Index Name</th><th>Type</th><th>Columns / Definition</th></tr></thead><tbody>{idx_rows_html}</tbody></table>
                    </div>
                    {drop_section}
                    """
                else:
                    th_html = "".join(f"<th class='mono' style='font-size:12px;'>{esc_html(c['name'])}</th>" for c in cols)
                    tr_html = ""
                    for r in rows:
                        tds = ""
                        for c in cols:
                            val_str = "" if r.get(c["name"]) is None else str(r.get(c["name"]))
                            short_v = (val_str[:75] + "...") if len(val_str) > 75 else val_str
                            tds += f"<td style='max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px;' title='{esc_attr(val_str)}'>{esc_html(short_v)}</td>"
                        pk_val = r.get(pk_col, "")
                        row_actions = ""
                        if pk_col:
                            row_actions = f"""
                            <td style="white-space:nowrap;">
                              <div style="display:flex;gap:6px;align-items:center;">
                                <a href="/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}&edit_pk_col={esc_attr(pk_col)}&edit_pk_val={esc_attr(str(pk_val))}" class="ws-btn ws-btn-sm">Edit</a>
                                <form method="post" action="/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}" style="margin:0;">
                                  <input type="hidden" name="action" value="delete_row" />
                                  <input type="hidden" name="table" value="{esc_attr(selected_tbl)}" />
                                  <input type="hidden" name="pk_col" value="{esc_attr(pk_col)}" />
                                  <input type="hidden" name="pk_val" value="{esc_attr(str(pk_val))}" />
                                  <button type="submit" class="ws-btn ws-btn-sm" style="color:#b91c1c;">Delete</button>
                                </form>
                              </div>
                            </td>
                            """
                        tr_html += f"<tr style='height:38px;'>{tds}{row_actions}</tr>"

                    if not tr_html:
                        tr_html = f"<tr><td colspan='{len(cols) + 1}' class='ws-muted' style='text-align:center;padding:24px;'>No rows found in this table.</td></tr>"

                    insert_inputs = "".join(
                        f"""
                        <div class="ws-field" style="margin-bottom:8px;">
                          <label class="ws-label mono" style="font-size:12px;">{esc_html(c['name'])} <span class="ws-muted">({esc_html(c['type'])})</span></label>
                          <input class="ws-input mono" type="text" name="col__{esc_attr(c['name'])}" placeholder="{'auto-increment (optional)' if c['pk'] else ''}" />
                        </div>
                        """
                        for c in cols
                    )

                    total_pages = max(1, (total_rows + limit - 1) // limit)
                    pager = "<div style='display:flex;gap:8px;align-items:center;margin-top:12px;'>"
                    if page > 1:
                        pager += f"<a href='/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}&paged={page - 1}&s={esc_attr(search_q)}' class='ws-btn ws-btn-sm'>← Prev</a>"
                    pager += f"<span class='ws-muted tabular-nums'>Page {page} of {total_pages} ({total_rows} rows)</span>"
                    if page < total_pages:
                        pager += f"<a href='/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}&paged={page + 1}&s={esc_attr(search_q)}' class='ws-btn ws-btn-sm'>Next →</a>"
                    pager += "</div>"

                    browser_html = f"""
                    {header_bar}
                    {edit_panel_html}
                    <div class="ws-table-wrap" style="overflow-x:auto;">
                      <table class="ws-table">
                        <thead><tr>{th_html}{'<th>Actions</th>' if pk_col else ''}</tr></thead>
                        <tbody>{tr_html}</tbody>
                      </table>
                    </div>
                    {pager}
                    <details style="margin-top:18px;border:1px solid #e2e8f0;border-radius:8px;padding:12px;background:#f8fafc;">
                      <summary style="font-weight:700;cursor:pointer;font-size:13.5px;">+ Insert New Row into {esc_html(selected_tbl)}</summary>
                      <form method="post" action="/ws-admin/database?tab=tables&table={esc_attr(selected_tbl)}" style="margin-top:12px;">
                        <input type="hidden" name="action" value="insert_row" />
                        <input type="hidden" name="table" value="{esc_attr(selected_tbl)}" />
                        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;">
                          {insert_inputs}
                        </div>
                        <button type="submit" class="ws-btn ws-btn-primary" style="margin-top:10px;">Insert Row</button>
                      </form>
                    </details>
                    """
            except Exception as exc:
                browser_html = f"<div class='ws-notice ws-notice-error'>{esc_html(str(exc))}</div>"

        content = f"""
        <div style="display:grid;grid-template-columns:260px minmax(0,1fr);gap:18px;align-items:start;">
          <div class="ws-card" style="padding:12px;">
            <input type="search" class="ws-input" placeholder="Search tables..." oninput="filterDbTables(this.value)" style="margin-bottom:10px;font-size:12.5px;" />
            <div style="max-height:600px;overflow-y:auto;">{table_list_html}</div>
          </div>
          <div class="ws-card" style="min-width:0;">
            {browser_html}
          </div>
        </div>
        <script>
          function filterDbTables(q) {{
            var term = (q || '').toLowerCase();
            var items = document.querySelectorAll('.ws-tbl-nav-item');
            for (var i = 0; i < items.length; i++) {{
              var name = items[i].getAttribute('data-tname') || '';
              items[i].style.display = name.indexOf(term) !== -1 ? 'flex' : 'none';
            }}
          }}
        </script>
        """

    elif tab == "schema":
        content = f"""
        <div class="ws-card" style="max-width:780px;">
          <h3 class="ws-card-title">Create Custom Database Table ({esc_html(parity['engine_label'])})</h3>
          <p class="ws-muted" style="margin-bottom:16px;">Design custom application tables. An auto-increment primary key <code class="mono">id</code> is added automatically and table prefix <code class="mono">{esc_html(p)}</code> is applied cleanly for any selected DB engine.</p>
          <form method="post" action="/ws-admin/database?tab=schema">
            <input type="hidden" name="action" value="create_table" />
            <div class="ws-field">
              <label class="ws-label" for="new_table_name">Table Name (e.g. <code>invoices</code> becomes <code>{esc_html(p)}invoices</code>)</label>
              <input id="new_table_name" class="ws-input mono" type="text" name="new_table_name" placeholder="invoices" required />
            </div>

            <div style="margin:14px 0 8px;display:flex;justify-content:space-between;align-items:center;">
              <strong style="font-size:13.5px;">Columns</strong>
              <button type="button" class="ws-btn ws-btn-sm" onclick="addSchemaColRow()">+ Add Column</button>
            </div>
            <div id="ws-schema-cols" style="display:grid;gap:8px;margin-bottom:16px;">
              <div style="display:grid;grid-template-columns:1fr 180px auto;gap:8px;">
                <input class="ws-input mono" type="text" name="col_names" value="title" placeholder="column_name" required />
                <select name="col_types" class="ws-select"><option value="VARCHAR" selected>VARCHAR(255)</option><option value="TEXT">TEXT</option><option value="INTEGER">INTEGER</option><option value="BOOLEAN">BOOLEAN</option><option value="DATETIME">DATETIME</option></select>
                <button type="button" class="ws-btn ws-btn-sm" onclick="this.parentElement.remove()">Remove</button>
              </div>
              <div style="display:grid;grid-template-columns:1fr 180px auto;gap:8px;">
                <input class="ws-input mono" type="text" name="col_names" value="amount" placeholder="column_name" />
                <select name="col_types" class="ws-select"><option value="VARCHAR">VARCHAR(255)</option><option value="TEXT">TEXT</option><option value="INTEGER" selected>INTEGER</option><option value="BOOLEAN">BOOLEAN</option><option value="DATETIME">DATETIME</option></select>
                <button type="button" class="ws-btn ws-btn-sm" onclick="this.parentElement.remove()">Remove</button>
              </div>
            </div>
            <button type="submit" class="ws-btn ws-btn-primary">Create Table in Active Database</button>
          </form>
        </div>
        <script>
          function addSchemaColRow() {{
            var wrap = document.getElementById('ws-schema-cols');
            var div = document.createElement('div');
            div.style.cssText = 'display:grid;grid-template-columns:1fr 180px auto;gap:8px;';
            div.innerHTML = '<input class="ws-input mono" type="text" name="col_names" placeholder="column_name" required />'
              + '<select name="col_types" class="ws-select"><option value="TEXT">TEXT</option><option value="VARCHAR">VARCHAR(255)</option><option value="INTEGER">INTEGER</option><option value="BOOLEAN">BOOLEAN</option><option value="DATETIME">DATETIME</option></select>'
              + '<button type="button" class="ws-btn ws-btn-sm" onclick="this.parentElement.remove()">Remove</button>';
            wrap.appendChild(div);
          }}
        </script>
        """

    elif tab == "sql":
        sample_sql = sql_input or f"SELECT ID, post_title, post_status, post_type FROM {p}posts ORDER BY ID DESC LIMIT 15;"
        history = get_option("ws_db_sql_history", [])
        if not isinstance(history, list):
            history = []
        hist_html = ""
        if history:
            hist_btns = "".join(
                f'<button type="button" class="ws-btn ws-btn-sm mono" style="max-width:340px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" onclick="setSqlQuery(this.dataset.sql)" data-sql="{esc_attr(h)}">{esc_html(h)}</button>'
                for h in history[:8]
            )
            hist_html = f"<div style='margin-top:12px;'><div class='ws-muted' style='font-size:12px;margin-bottom:6px;'>Recent Queries</div><div style='display:flex;gap:6px;flex-wrap:wrap;'>{hist_btns}</div></div>"

        res_html = ""
        for idx, r in enumerate(sql_results, start=1):
            if r["is_select"]:
                ths = "".join(f"<th class='mono'>{esc_html(str(c))}</th>" for c in r["columns"])
                trs = "".join(
                    "<tr style='height:38px;'>" + "".join(f"<td>{esc_html(str(row.get(c, ''))[:120])}</td>" for c in r["columns"]) + "</tr>"
                    for row in r["rows"]
                )
                res_html += f"""
                <div class="ws-card" style="margin-top:14px;">
                  <div class="ws-muted tabular-nums" style="margin-bottom:8px;">Result #{idx} · {r['affected']} row(s) returned</div>
                  <div class="ws-table-wrap" style="overflow-x:auto;">
                    <table class="ws-table"><thead><tr>{ths}</tr></thead><tbody>{trs or '<tr><td class="ws-muted">Empty result set</td></tr>'}</tbody></table>
                  </div>
                </div>
                """
            else:
                res_html += f"<div class='ws-notice ws-notice-success' style='margin-top:12px;'>Statement #{idx} executed ({r['affected']} row(s) affected).</div>"

        content = f"""
        <div class="ws-card">
          <h3 class="ws-card-title">{ui_icon('terminal', 16, '#0284c7')} Interactive SQL Console ({esc_html(parity['engine_label'])})</h3>
          <p class="ws-muted">Execute single or batched SQL queries directly on your active database. Active prefix: <code class="mono">{esc_html(p)}</code>.</p>
          <form method="post" action="/ws-admin/database?tab=sql">
            <input type="hidden" name="action" value="run_sql" />
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
              <button type="button" class="ws-btn ws-btn-sm" onclick="setSqlQuery('SELECT ID, post_title, post_status, post_type FROM {p}posts ORDER BY ID DESC LIMIT 20;')">List Posts</button>
              <button type="button" class="ws-btn ws-btn-sm" onclick="setSqlQuery('SELECT option_name, option_value FROM {p}options ORDER BY option_id ASC LIMIT 30;')">List Options</button>
              <button type="button" class="ws-btn ws-btn-sm" onclick="setSqlQuery('SELECT ID, user_login, user_email, user_role FROM {p}users;')">List Users</button>
            </div>
            <textarea id="ws-sql-input" name="sql_query" class="ws-textarea mono" rows="7" style="font-size:13px;background:#0f172a;color:#e2e8f0;border-color:#1e293b;padding:14px;">{esc_html(sample_sql)}</textarea>
            <button type="submit" class="ws-btn ws-btn-primary" style="margin-top:10px;">{ui_icon('play', 14)} Execute SQL</button>
          </form>
          {hist_html}
        </div>
        {res_html}
        <script>
          function setSqlQuery(q) {{ document.getElementById('ws-sql-input').value = q; }}
        </script>
        """

    elif tab == "projects":
        all_targets = list_all_project_targets()
        target_opts = "".join(
            f'<option value="{esc_attr(t["key"])}" {"selected" if str(query.get("target") or "") == t["key"] else ""}>{esc_html(t["scope_label"])}: {esc_html(t["name"])} ({esc_html(t["folder_display"])})</option>'
            for t in all_targets
        )

        studio_db_cnt = sum(1 for d in proj_dbs if str(d.get("project_key") or "").startswith("studio:"))
        pub_db_cnt = sum(1 for d in proj_dbs if str(d.get("project_key") or "").startswith("pub:"))
        initial_scope = "studio" if ctx == "studio" else ("public_html" if ctx == "public-html" else "all")

        db_rows = ""
        for pdb in proj_dbs:
            pkey = str(pdb.get("project_key") or "")
            row_scope = "studio" if pkey.startswith("studio:") else ("public_html" if pkey.startswith("pub:") else "other")
            row_hidden = initial_scope != "all" and row_scope != initial_scope
            sz_lbl = f"{round(pdb['size_bytes'] / 1024, 1)} KB" if pdb["size_bytes"] >= 1024 else (f"{pdb['size_bytes']} B" if pdb["browsable"] else "External")
            env_lbl = "Wired in .env" if pdb["env_wired"] else "Local file"
            is_sel = selected_proj_db == pdb["db_id"]
            if pdb["browsable"]:
                act_btns = f"""
                <a href="/ws-admin/database?tab=projects{ctx_qs}&proj_db={quote(pdb['db_id'])}" class="ws-btn ws-btn-sm {'ws-btn-primary' if is_sel else 'ws-btn-dark'}">{ui_icon('terminal', 12)} Open Studio</a>
                <a href="/ws-admin/database?tab=projects{ctx_qs}&export_proj_db={quote(pdb['db_id'])}" class="ws-btn ws-btn-sm">{ui_icon('download', 12)} .SQL</a>
                <form method="post" action="/ws-admin/database?tab=projects{ctx_qs}" style="display:inline;margin:0;" onsubmit="return confirm('Delete this project SQLite file?');">
                  <input type="hidden" name="action" value="delete_project_db" />
                  <input type="hidden" name="ctx" value="{esc_attr(ctx)}" />
                  <input type="hidden" name="proj_db" value="{esc_attr(pdb['db_id'])}" />
                  <button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">{ui_icon('trash', 12)}</button>
                </form>
                """
            else:
                act_btns = f'<a href="{esc_url(pdb["manage_url"])}" class="ws-btn ws-btn-sm">{ui_icon("sliders", 12)} Edit .env</a>'
            hay = f"{pdb['scope_label']} {pdb['project_name']} {pdb['folder_display']} {pdb['db_name']} {pdb['engine']}".lower()
            db_rows += f"""
            <tr class="ws-pdb-row" data-scope="{esc_attr(row_scope)}" data-search="{esc_attr(hay)}" style="height:46px;{'display:none;' if row_hidden else ''}{'background:#f0f9ff;' if is_sel else ''}">
              <td>
                <div style="display:flex;align-items:center;gap:10px;">
                  {db_engine_icon(pdb['engine'], 28)}
                  <div>
                    <div><strong>{esc_html(pdb['scope_label'])}</strong> · {esc_html(pdb['project_name'])}</div>
                    <div class="ws-muted mono" style="font-size:11.5px;">{esc_html(pdb['folder_display'])}</div>
                  </div>
                </div>
              </td>
              <td class="mono" style="font-size:12.5px;">{esc_html(pdb['db_name'])}<div class="ws-muted" style="font-size:11.5px;">{esc_html(pdb['engine'].upper())} · {esc_html(env_lbl)}</div></td>
              <td class="mono tabular-nums">{pdb['table_count'] if pdb['browsable'] else '—'}</td>
              <td class="mono tabular-nums">{esc_html(sz_lbl)}</td>
              <td><div style="display:flex;gap:6px;flex-wrap:wrap;">{act_btns}</div></td>
            </tr>
            """
        if not db_rows:
            db_rows = '<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:24px;">No per-project databases found yet. Create one below for any Studio app or Public html project.</td></tr>'

        inspector_html = ""
        if selected_proj_db:
            sel_tgt, sel_db_path, sel_rel = resolve_project_db_id(selected_proj_db)
            if sel_tgt and sel_db_path:
                ptables = list_project_tables(sel_db_path)
                sel_tbl = str(query.get("ptable") or form.get("proj_table") or (ptables[0]["name"] if ptables else ""))
                ptbl_nav = "".join(
                    f'<a href="/ws-admin/database?tab=projects{ctx_qs}&proj_db={quote(selected_proj_db)}&ptable={quote(t["name"])}" '
                    f'style="display:flex;justify-content:space-between;padding:7px 10px;border-radius:6px;text-decoration:none;font-size:13px;'
                    f'{"background:#e0f2fe;color:#0369a1;font-weight:700;" if sel_tbl == t["name"] else "color:#334155;"}" class="mono">'
                    f'<span>{esc_html(t["name"])}</span><span class="tabular-nums">{t["rows"]}</span></a>'
                    for t in ptables
                ) or '<div class="ws-muted" style="font-size:12.5px;padding:8px;">No tables yet. Create one below or run CREATE TABLE in SQL Console.</div>'

                tbl_view = ""
                if sel_tbl and any(t["name"] == sel_tbl for t in ptables):
                    p_page = max(1, int(query.get("ppage", "1") or 1)) if str(query.get("ppage", "1")).isdigit() else 1
                    p_search = str(query.get("ps", ""))
                    bdata = browse_project_table(sel_db_path, sel_tbl, page=p_page, limit=40, search=p_search)
                    p_cols = bdata["columns"]
                    pk_c = bdata["pk_col"]
                    p_ths = "".join(f'<th class="mono">{esc_html(c["name"])}</th>' for c in p_cols)
                    p_trs = ""
                    for r in bdata["rows"]:
                        tds = "".join(f'<td style="max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc_html(str(r.get(c["name"], "")))}</td>' for c in p_cols)
                        del_td = ""
                        if pk_c:
                            del_td = f"""
                            <td>
                              <form method="post" action="/ws-admin/database?tab=projects{ctx_qs}&proj_db={quote(selected_proj_db)}&ptable={quote(sel_tbl)}" style="margin:0;">
                                <input type="hidden" name="action" value="proj_delete_row" />
                                <input type="hidden" name="ctx" value="{esc_attr(ctx)}" />
                                <input type="hidden" name="proj_db" value="{esc_attr(selected_proj_db)}" />
                                <input type="hidden" name="proj_table" value="{esc_attr(sel_tbl)}" />
                                <input type="hidden" name="pk_col" value="{esc_attr(pk_c)}" />
                                <input type="hidden" name="pk_val" value="{esc_attr(str(r.get(pk_c, '')))}" />
                                <button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">Delete</button>
                              </form>
                            </td>
                            """
                        p_trs += f"<tr>{tds}{del_td}</tr>"
                    if not p_trs:
                        p_trs = f'<tr><td colspan="{len(p_cols) + 1}" class="ws-muted" style="text-align:center;padding:18px;">Table is empty.</td></tr>'

                    ins_fields = "".join(
                        f'<div class="ws-field" style="margin-bottom:8px;"><label class="ws-label mono" style="font-size:12px;">{esc_html(c["name"])} ({esc_html(c["type"])})</label>'
                        f'<input type="text" name="pcol__{esc_attr(c["name"])}" class="ws-input mono" placeholder="{"auto-increment (optional)" if c["pk"] else ""}" /></div>'
                        for c in p_cols
                    )
                    tbl_view = f"""
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
                      <div>
                        <strong class="mono" style="font-size:15px;">{esc_html(sel_tbl)}</strong>
                        <span class="ws-muted tabular-nums" style="margin-left:8px;font-size:12.5px;">{bdata['total']} row(s)</span>
                      </div>
                      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
                        <form method="get" action="/ws-admin/database" style="display:flex;gap:6px;margin:0;">
                          <input type="hidden" name="tab" value="projects" />
                          {f'<input type="hidden" name="ctx" value="{esc_attr(ctx)}" />' if ctx else ''}
                          <input type="hidden" name="proj_db" value="{esc_attr(selected_proj_db)}" />
                          <input type="hidden" name="ptable" value="{esc_attr(sel_tbl)}" />
                          <input type="search" name="ps" value="{esc_attr(p_search)}" class="ws-input" style="padding:4px 10px;font-size:12.5px;" placeholder="Filter rows..." />
                          <button type="submit" class="ws-btn ws-btn-sm">Search</button>
                        </form>
                        <form method="post" action="/ws-admin/database?tab=projects{ctx_qs}&proj_db={quote(selected_proj_db)}" style="margin:0;" onsubmit="return confirm('Drop table {esc_attr(sel_tbl)}?');">
                          <input type="hidden" name="action" value="proj_drop_table" />
                          <input type="hidden" name="ctx" value="{esc_attr(ctx)}" />
                          <input type="hidden" name="proj_db" value="{esc_attr(selected_proj_db)}" />
                          <input type="hidden" name="proj_table" value="{esc_attr(sel_tbl)}" />
                          <button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">Drop Table</button>
                        </form>
                      </div>
                    </div>
                    <div class="ws-table-wrap" style="overflow-x:auto;">
                      <table class="ws-table"><thead><tr>{p_ths}{'<th>Action</th>' if pk_c else ''}</tr></thead><tbody>{p_trs}</tbody></table>
                    </div>
                    <details style="margin-top:12px;border:1px solid #e2e8f0;border-radius:6px;padding:10px;background:#f8fafc;">
                      <summary style="font-weight:700;cursor:pointer;font-size:13px;">+ Insert Row into {esc_html(sel_tbl)}</summary>
                      <form method="post" action="/ws-admin/database?tab=projects{ctx_qs}&proj_db={quote(selected_proj_db)}&ptable={quote(sel_tbl)}" style="margin-top:10px;">
                        <input type="hidden" name="action" value="proj_insert_row" />
                        <input type="hidden" name="ctx" value="{esc_attr(ctx)}" />
                        <input type="hidden" name="proj_db" value="{esc_attr(selected_proj_db)}" />
                        <input type="hidden" name="proj_table" value="{esc_attr(sel_tbl)}" />
                        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;">{ins_fields}</div>
                        <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm" style="margin-top:8px;">Insert Row</button>
                      </form>
                    </details>
                    """

                psql_res_html = ""
                for idx_r, r in enumerate(proj_sql_results, start=1):
                    if r["is_select"]:
                        ths = "".join(f'<th class="mono">{esc_html(str(c))}</th>' for c in r["columns"])
                        trs = "".join("<tr>" + "".join(f"<td>{esc_html(str(rw.get(c, ''))[:120])}</td>" for c in r["columns"]) + "</tr>" for rw in r["rows"])
                        psql_res_html += f'<div style="margin-top:10px;"><div class="ws-muted" style="font-size:12px;margin-bottom:4px;">Result #{idx_r} · {r["affected"]} row(s)</div><div class="ws-table-wrap"><table class="ws-table"><thead><tr>{ths}</tr></thead><tbody>{trs or "<tr><td class=ws-muted>No rows</td></tr>"}</tbody></table></div></div>'
                    else:
                        psql_res_html += f'<div class="ws-notice ws-notice-success" style="margin-top:10px;">Statement #{idx_r} executed ({r["affected"]} row(s) affected).</div>'

                sample_psql = proj_sql_input or (f"SELECT * FROM {sel_tbl} LIMIT 25;" if sel_tbl else "SELECT name FROM sqlite_master WHERE type='table';")
                inspector_html = f"""
                <div class="ws-card" style="margin-bottom:20px;">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;padding-bottom:12px;border-bottom:1px solid #e2e8f0;">
                    <div style="display:flex;align-items:center;gap:10px;">
                      {db_engine_icon('sqlite', 34)}
                      <div>
                        <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">Project SQLite Studio — {esc_html(sel_tgt['scope_label'])}: {esc_html(sel_tgt['name'])} (<span class="mono">{esc_html(sel_rel)}</span>)</h3>
                        <div class="ws-muted mono" style="font-size:12px;margin-top:2px;">{esc_html(str(sel_db_path))}</div>
                      </div>
                    </div>
                    <div style="display:flex;gap:8px;">
                      <a href="/ws-admin/database?tab=projects{ctx_qs}&export_proj_db={quote(selected_proj_db)}" class="ws-btn ws-btn-sm">{ui_icon('download', 13)} Export .SQL</a>
                      <a href="/ws-admin/database?tab=projects{ctx_qs}" class="ws-btn ws-btn-sm">Close Studio</a>
                    </div>
                  </div>
                  <div style="display:grid;grid-template-columns:250px minmax(0,1fr);gap:18px;align-items:start;">
                    <div style="border-right:1px solid #e2e8f0;padding-right:14px;">
                      <div class="ws-label" style="margin-bottom:8px;">Tables ({len(ptables)})</div>
                      <div style="display:grid;gap:4px;margin-bottom:16px;">{ptbl_nav}</div>
                      <details style="border:1px solid #e2e8f0;border-radius:6px;padding:10px;background:#f8fafc;">
                        <summary style="font-weight:700;cursor:pointer;font-size:12.5px;">+ Create New Table</summary>
                        <form method="post" action="/ws-admin/database?tab=projects{ctx_qs}&proj_db={quote(selected_proj_db)}" style="margin-top:8px;">
                          <input type="hidden" name="action" value="proj_create_table" />
                          <input type="hidden" name="ctx" value="{esc_attr(ctx)}" />
                          <input type="hidden" name="proj_db" value="{esc_attr(selected_proj_db)}" />
                          <div class="ws-field"><label class="ws-label" style="font-size:11.5px;">Table Name</label><input class="ws-input mono" type="text" name="proj_table_name" placeholder="orders" required /></div>
                          <div id="ws-proj-cols" style="display:grid;gap:6px;margin-bottom:8px;">
                            <div style="display:grid;grid-template-columns:1fr 96px;gap:4px;"><input class="ws-input mono" style="padding:5px 8px;font-size:12px;" type="text" name="col_names" value="name" required /><select name="col_types" class="ws-select" style="padding:5px;font-size:12px;"><option value="TEXT">TEXT</option><option value="INTEGER">INT</option><option value="REAL">REAL</option></select></div>
                            <div style="display:grid;grid-template-columns:1fr 96px;gap:4px;"><input class="ws-input mono" style="padding:5px 8px;font-size:12px;" type="text" name="col_names" value="amount" /><select name="col_types" class="ws-select" style="padding:5px;font-size:12px;"><option value="TEXT">TEXT</option><option value="INTEGER" selected>INT</option><option value="REAL">REAL</option></select></div>
                          </div>
                          <button type="button" class="ws-btn ws-btn-sm" onclick="addProjColRow()" style="margin-bottom:8px;">+ Column</button>
                          <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm" style="width:100%;">Create Table</button>
                        </form>
                      </details>
                    </div>
                    <div style="min-width:0;">
                      <div style="margin-bottom:16px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                          <strong style="font-size:13.5px;display:inline-flex;align-items:center;gap:6px;">{ui_icon('terminal', 14, '#0284c7')} SQL Query — <span class="mono">{esc_html(sel_rel)}</span></strong>
                        </div>
                        <form method="post" action="/ws-admin/database?tab=projects{ctx_qs}&proj_db={quote(selected_proj_db)}&ptable={quote(sel_tbl)}">
                          <input type="hidden" name="action" value="run_proj_sql" />
                          <input type="hidden" name="ctx" value="{esc_attr(ctx)}" />
                          <input type="hidden" name="proj_db" value="{esc_attr(selected_proj_db)}" />
                          <input type="hidden" name="proj_table" value="{esc_attr(sel_tbl)}" />
                          <textarea name="proj_sql_query" rows="4" class="ws-textarea mono" style="font-size:12.5px;background:#0f172a;color:#e2e8f0;border-color:#1e293b;padding:12px;">{esc_html(sample_psql)}</textarea>
                          <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm" style="margin-top:8px;">{ui_icon('play', 13)} Execute SQL</button>
                        </form>
                        {psql_res_html}
                      </div>
                      <div style="padding-top:14px;border-top:1px solid #e2e8f0;">
                        {tbl_view}
                      </div>
                    </div>
                  </div>
                </div>
                <script>
                  function addProjColRow() {{
                    var w = document.getElementById('ws-proj-cols');
                    var d = document.createElement('div');
                    d.style.cssText = 'display:grid;grid-template-columns:1fr 96px;gap:4px;';
                    d.innerHTML = '<input class="ws-input mono" style="padding:5px 8px;font-size:12px;" type="text" name="col_names" placeholder="col_name" required /><select name="col_types" class="ws-select" style="padding:5px;font-size:12px;"><option value="TEXT">TEXT</option><option value="INTEGER">INT</option><option value="REAL">REAL</option></select>';
                    w.appendChild(d);
                  }}
                </script>
                """

        content = f"""
        <div class="ws-grid-3" style="margin-bottom:20px;">
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 18px;">
            <div>
              <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Total Project Databases</div>
              <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{len(proj_dbs)}</div>
            </div>
            <div class="ws-icon-box" style="background:#eff6ff;color:#0284c7;">{ui_icon('database', 20, '#0284c7')}</div>
          </div>
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 18px;">
            <div>
              <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Studio App Databases</div>
              <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{studio_db_cnt}</div>
            </div>
            <div class="ws-icon-box" style="background:#f0fdf4;color:#15803d;">{ui_icon('studio', 20, '#15803d')}</div>
          </div>
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 18px;">
            <div>
              <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Public html Databases</div>
              <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{pub_db_cnt}</div>
            </div>
            <div class="ws-icon-box" style="background:#fff7ed;color:#b45309;">{ui_icon('globe', 20, '#b45309')}</div>
          </div>
        </div>

        {inspector_html}

        <div class="ws-card" style="margin-bottom:20px;">
          <h3 class="ws-card-title">{ui_icon('plus', 16, '#0284c7')} Create or Connect Database for a Studio / Public html Project</h3>
          <p class="ws-muted" style="margin-bottom:14px;">Provision an isolated SQLite database inside any project folder or wire external MySQL / PostgreSQL / MariaDB credentials directly into its <code class="mono">.env</code>.</p>
          <form method="post" action="/ws-admin/database?tab=projects{ctx_qs}">
            <input type="hidden" name="action" value="create_project_db" />
            <input type="hidden" name="ctx" value="{esc_attr(ctx)}" />
            <div class="ws-grid-2">
              <div class="ws-field">
                <label class="ws-label" for="pdb_target">Target Project (Studio or Public html)</label>
                <select id="pdb_target" name="target_project" class="ws-select" required>{target_opts or '<option value="">No Studio or Public html projects found</option>'}</select>
              </div>
              <div class="ws-field">
                <label class="ws-label" for="pdb_engine">Database Engine</label>
                <select id="pdb_engine" name="db_engine" class="ws-select" onchange="toggleProjDbMode(this.value)">
                  <option value="sqlite">SQLite (Isolated .db File inside Project Folder)</option>
                  <option value="mysql">External MySQL (.env Connection)</option>
                  <option value="mariadb">External MariaDB (.env Connection)</option>
                  <option value="postgresql">External PostgreSQL (.env Connection)</option>
                </select>
              </div>
            </div>
            <div id="pdb-sqlite-fields" class="ws-grid-2">
              <div class="ws-field">
                <label class="ws-label">SQLite Database Filename</label>
                <input class="ws-input mono" type="text" name="db_filename" value="app.db" placeholder="e.g. app.db, shop.db, database.sqlite" />
              </div>
              <div class="ws-field">
                <label class="ws-label">Starter Table Name (optional)</label>
                <input class="ws-input mono" type="text" name="initial_table" value="app_items" placeholder="e.g. app_items or leave blank" />
              </div>
            </div>
            <div id="pdb-sqlite-opt" style="margin-bottom:12px;">
              <label style="display:flex;align-items:center;gap:8px;font-size:13px;">
                <input type="checkbox" name="store_hidden" value="1" /> Store inside protected <code class="mono">.data/</code> subfolder
              </label>
            </div>
            <div id="pdb-ext-fields" style="display:none;">
              <div class="ws-grid-2">
                <div class="ws-field"><label class="ws-label">Host</label><input class="ws-input mono" type="text" name="ext_host" value="127.0.0.1" /></div>
                <div class="ws-field"><label class="ws-label">Port</label><input class="ws-input mono" type="text" name="ext_port" placeholder="3306 or 5432" /></div>
              </div>
              <div class="ws-grid-2">
                <div class="ws-field"><label class="ws-label">Database Name</label><input class="ws-input mono" type="text" name="ext_db_name" placeholder="project_db" /></div>
                <div class="ws-field"><label class="ws-label">Username</label><input class="ws-input mono" type="text" name="ext_user" placeholder="db_user" /></div>
              </div>
              <div class="ws-grid-2">
                <div class="ws-field"><label class="ws-label">Password</label><input class="ws-input mono" type="password" name="ext_password" placeholder="Optional for local" /></div>
                <div class="ws-field" style="display:flex;align-items:flex-end;padding-bottom:6px;">
                  <label style="display:flex;align-items:center;gap:8px;font-size:13px;"><input type="checkbox" name="test_remote" value="1" /> Test live TCP connection before saving .env</label>
                </div>
              </div>
            </div>
            <button type="submit" class="ws-btn ws-btn-primary">{ui_icon('plus', 14)} Create &amp; Wire Project Database</button>
          </form>
        </div>

        <div class="ws-card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:14px;">
            <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('database', 16, '#0284c7')} Provisioned Project Databases</h3>
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
              <input id="ws_pdb_search" type="search" class="ws-input" style="width:195px;padding:6px 10px;font-size:12.5px;" placeholder="Filter projects, files..." oninput="wsFilterProjDbs()" />
              <div class="ws-segmented" role="tablist" aria-label="Filter databases by scope">
                <button type="button" class="ws-seg-btn{' is-active' if initial_scope == 'all' else ''}" data-pdb-scope="all" onclick="wsSetPdbScope(this)">All ({len(proj_dbs)})</button>
                <button type="button" class="ws-seg-btn{' is-active' if initial_scope == 'studio' else ''}" data-pdb-scope="studio" onclick="wsSetPdbScope(this)">Studio ({studio_db_cnt})</button>
                <button type="button" class="ws-seg-btn{' is-active' if initial_scope == 'public_html' else ''}" data-pdb-scope="public_html" onclick="wsSetPdbScope(this)">Public html ({pub_db_cnt})</button>
              </div>
            </div>
          </div>
          <div class="ws-table-wrap">
            <table class="ws-table">
              <thead><tr><th>Project &amp; Folder</th><th>Database / Engine</th><th>Tables</th><th>Size</th><th>Actions</th></tr></thead>
              <tbody>{db_rows}</tbody>
            </table>
          </div>
        </div>
        <script>
          var wsCurPdbScope = '{initial_scope}';
          function wsSetPdbScope(btn) {{
            wsCurPdbScope = btn.getAttribute('data-pdb-scope') || 'all';
            document.querySelectorAll('[data-pdb-scope]').forEach(function(b) {{
              b.classList.toggle('is-active', b === btn);
            }});
            wsFilterProjDbs();
          }}
          function wsFilterProjDbs() {{
            var qEl = document.getElementById('ws_pdb_search');
            var q = qEl ? qEl.value.trim().toLowerCase() : '';
            document.querySelectorAll('.ws-pdb-row').forEach(function(tr) {{
              var sc = tr.getAttribute('data-scope') || '';
              var hay = tr.getAttribute('data-search') || '';
              var okS = (wsCurPdbScope === 'all' || sc === wsCurPdbScope);
              var okQ = (!q || hay.indexOf(q) !== -1);
              tr.style.display = (okS && okQ) ? '' : 'none';
            }});
          }}
          function toggleProjDbMode(val) {{
            var isSq = val === 'sqlite';
            document.getElementById('pdb-sqlite-fields').style.display = isSq ? 'grid' : 'none';
            document.getElementById('pdb-sqlite-opt').style.display = isSq ? 'block' : 'none';
            document.getElementById('pdb-ext-fields').style.display = isSq ? 'none' : 'block';
          }}
        </script>
        """

    else:  # transfer
        dialect_opts = "".join(
            f'<option value="{ek}">{esc_html(meta["label"])}</option>'
            for ek, meta in SUPPORTED_DATABASES.items()
        )
        content = f"""
        <div class="ws-grid-2">
          <div class="ws-card">
            <h3 class="ws-card-title">Export Full Database (.SQL)</h3>
            <p class="ws-muted">Generate a complete schema + data <code>.sql</code> archive tailored for WordPress MySQL (InnoDB utf8mb4), MariaDB, PostgreSQL, SQL Server, Oracle, or SQLite.</p>
            <form method="post" action="/ws-admin/database?tab=transfer">
              <input type="hidden" name="action" value="export_sql" />
              <div class="ws-field">
                <label class="ws-label">Target SQL Dialect</label>
                <select name="target_dialect" class="ws-select">
                  {dialect_opts}
                </select>
              </div>
              <div class="ws-field">
                <label class="ws-label">Export Table Prefix (use <code>wp_</code> for WordPress MySQL)</label>
                <input class="ws-input mono" type="text" name="export_prefix" value="wp_" />
              </div>
              <button type="submit" class="ws-btn ws-btn-primary">Download .SQL Dump</button>
            </form>
          </div>

          <div class="ws-card">
            <h3 class="ws-card-title">Import WordPress / Workshop .SQL Dump</h3>
            <p class="ws-muted">Upload any <code>.sql</code> backup or WordPress MySQL dump to import into your active database.</p>
            <form method="post" action="/ws-admin/database?tab=transfer" enctype="multipart/form-data">
              <input type="hidden" name="action" value="import_sql" />
              <div class="ws-field">
                <label class="ws-label">Upload .SQL File</label>
                <input class="ws-input" type="file" name="sql_file" accept=".sql,.txt" />
              </div>
              <div class="ws-field">
                <label class="ws-label">Or Paste SQL Statements</label>
                <textarea class="ws-textarea mono" name="sql_dump_text" rows="5" placeholder="INSERT INTO wp_posts ..."></textarea>
              </div>
              <label style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">
                <input type="checkbox" name="remap_wp_prefix" value="1" checked />
                Auto-map <code>wp_*</code> table names to active prefix (<code class="mono">{esc_html(p)}*</code>)
              </label>
              <button type="submit" class="ws-btn ws-btn-dark">Run SQL Import</button>
            </form>
          </div>
        </div>
        """

    if tab == "projects" and ctx == "studio":
        from ws_admin.views_app_studio import studio_subnav_tabs

        body = f"""
        <div class="ws-page-header">
          <div>
            <h1 class="ws-page-title">{ui_icon('database', 22, '#0284c7')} Studio — Project Databases &amp; SQL Studio</h1>
            <p class="ws-muted" style="margin:4px 0 0;">Manage isolated SQLite files, external DB connections, schemas, and live SQL queries for Studio applications.</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a href="/ws-admin/database?tab=projects" class="ws-btn">{ui_icon('sliders', 14)} Full Database Manager ↗</a>
            <a href="/ws-admin/app-studio" class="ws-btn ws-btn-dark">{ui_icon('studio', 14)} Apps &amp; Runtime</a>
          </div>
        </div>
        {studio_subnav_tabs("project-dbs")}
        {content}
        """
        menu_key, sub_key = "app-studio", "project-dbs"
        page_title_txt = "Studio — Project Databases"
    elif tab == "projects" and ctx == "public-html":
        from ws_admin.views_public_html import public_html_subnav_tabs

        body = f"""
        <div class="ws-page-header">
          <div>
            <h1 class="ws-page-title">{ui_icon('database', 22, '#0284c7')} Public html — Project Databases &amp; SQL Studio</h1>
            <p class="ws-muted" style="margin:4px 0 0;">Manage per-folder SQLite databases, external DB credentials, and live SQL tables inside <code class="mono">public_html</code>.</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a href="/ws-admin/database?tab=projects" class="ws-btn">{ui_icon('sliders', 14)} Full Database Manager ↗</a>
            <a href="/ws-admin/public-html" class="ws-btn ws-btn-dark">{ui_icon('folder', 14)} File Manager</a>
          </div>
        </div>
        {public_html_subnav_tabs("pub-dbs")}
        {content}
        """
        menu_key, sub_key = "public-html", "pub-dbs"
        page_title_txt = "Public html — Project Databases"
    else:
        body = f"""
        <div class="ws-page-header">
          <div>
            <h1 class="ws-page-title">{db_engine_icon(active_cfg['engine'], 28)} Database Manager</h1>
            <div class="ws-muted" style="margin-top:2px;">{esc_html(parity['engine_label'])} · Prefix <code class="mono">{esc_html(p)}</code> · {parity['matched_tables']}/{parity['total_tables']} WordPress Core Tables</div>
          </div>
          <div style="display:flex;gap:8px;">
            <a href="/ws-admin/setup-config" class="ws-btn">{ui_icon('sliders', 14)} Connect / Switch DB</a>
            <a href="/ws-admin/maint/repair" class="ws-btn">{ui_icon('shield', 14)} Repair &amp; Optimize</a>
          </div>
        </div>
        {tabs_bar}
        {content}
        """
        menu_key, sub_key = "tools", "database"
        page_title_txt = "Database Manager"

    return 200, "text/html; charset=utf-8", render_admin_shell(
        page_title_txt, menu_key, body, current_user, notice, error, active_submenu=sub_key
    ), {}
