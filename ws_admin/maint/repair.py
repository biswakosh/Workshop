"""
Workshop Database Repair & Optimize Tool (`ws_admin/maint/repair.py`).
Python equivalent of `wp-admin/maint/repair.php`.
"""

from typing import Any
from ws_admin.templates import render_admin_shell
from ws_includes.db import get_connection, wsdb
from ws_includes.formatting import esc_html


def handle_repair(
    method: str,
    form: dict[str, Any],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    report: list[str] = []
    if method == "POST":
        res = wsdb.get_var("PRAGMA integrity_check")
        report.append(f"SQLite Integrity Check: {res}")
        if form.get("optimize"):
            conn = get_connection()
            conn.execute("VACUUM")
            report.append("Database VACUUM & index optimization completed.")

    report_html = "".join(f"<li class='mono'>{esc_html(r)}</li>" for r in report)
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Database Repair &amp; Optimize</h1></div>
    <div class="ws-card" style="max-width:600px;">
      <p>Run SQLite integrity verification and compact the Workshop database storage.</p>
      <form method="post" action="/ws-admin/maint/repair" style="display:flex;gap:10px;flex-wrap:wrap;">
        <button type="submit" name="repair" value="1" class="ws-btn ws-btn-primary">Repair &amp; Verify Database</button>
        <button type="submit" name="optimize" value="1" class="ws-btn">Repair &amp; Optimize (VACUUM)</button>
      </form>
      {f'<ul style="margin-top:16px;">{report_html}</ul>' if report_html else ''}
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Database Repair", "tools", body, current_user), {}
