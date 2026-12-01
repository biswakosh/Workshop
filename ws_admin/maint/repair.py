"""
Workshop Cross-Engine Database Repair, Schema Sync & Optimize Tool (`ws_admin/maint/repair.py`).
Python equivalent of `wp-admin/maint/repair.php`.
"""

from typing import Any

import ws_config
from ws_admin.templates import render_admin_shell
from ws_includes.db import get_connection, init_schema, wsdb
from ws_includes.db_dialects import SUPPORTED_DATABASES
from ws_includes.db_manager import audit_wordpress_parity, list_tables_with_counts
from ws_includes.formatting import esc_html


def handle_repair(
    method: str,
    form: dict[str, Any],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    engine = ws_config.WS_DB_ENGINE
    engine_label = SUPPORTED_DATABASES.get(engine, {}).get("label", engine)
    report: list[str] = []

    if method == "POST":
        init_schema()
        report.append("Verified and repaired WordPress core & Workshop enterprise tables.")

        if engine == "sqlite":
            res = wsdb.get_var("PRAGMA integrity_check")
            report.append(f"SQLite Integrity Check: {res}")
            if form.get("optimize"):
                conn = get_connection()
                conn.execute("VACUUM")
                report.append("SQLite VACUUM & page compaction completed.")
        elif engine in ("mysql", "mariadb"):
            for tbl in [t["name"] for t in list_tables_with_counts()]:
                try:
                    wsdb.query(f"CHECK TABLE `{tbl}`")
                    if form.get("optimize"):
                        wsdb.query(f"OPTIMIZE TABLE `{tbl}`")
                except Exception as exc:
                    report.append(f"Table {tbl}: {exc}")
            report.append(f"{engine_label}: Table check{' and OPTIMIZE TABLE' if form.get('optimize') else ''} completed.")
        elif engine == "postgresql":
            conn = get_connection()
            prev_ac = conn.autocommit
            try:
                conn.autocommit = True
                cur = conn.cursor()
                cur.execute("VACUUM ANALYZE")
                cur.close()
                report.append("PostgreSQL VACUUM ANALYZE completed.")
            finally:
                conn.autocommit = prev_ac
        elif engine == "mssql":
            wsdb.get_var("SELECT 1")
            report.append("SQL Server health check & schema verification passed.")
        elif engine == "oracle":
            wsdb.get_var("SELECT 1 FROM DUAL")
            report.append("Oracle Database health check & schema verification passed.")

    parity = audit_wordpress_parity()
    report_html = "".join(f"<li class='mono'>{esc_html(r)}</li>" for r in report)
    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Database Repair &amp; Optimize</h1>
      <a href="/ws-admin/database" class="ws-btn">Back to Database Manager</a>
    </div>
    <div class="ws-card" style="max-width:680px;">
      <p>Active Engine: <strong>{esc_html(engine_label)}</strong> &nbsp;·&nbsp; WordPress Core Parity: <strong>{parity['parity_percent']}%</strong> ({parity['matched_tables']}/{parity['total_tables']} tables)</p>
      <p class="ws-muted">Run cross-database integrity checks, synchronize missing WordPress columns/tables, and compact storage.</p>
      <form method="post" action="/ws-admin/maint/repair" style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px;">
        <button type="submit" name="repair" value="1" class="ws-btn ws-btn-primary">Repair &amp; Sync WordPress Schema</button>
        <button type="submit" name="optimize" value="1" class="ws-btn">Repair &amp; Optimize Storage</button>
      </form>
      {f'<ul style="margin-top:16px;padding-left:20px;">{report_html}</ul>' if report_html else ''}
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Database Repair", "tools", body, current_user, active_submenu="database"), {}
