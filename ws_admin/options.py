"""
Workshop All Settings (`ws_admin/options.py`).
Python equivalent of `wp-admin/options.php` — inspects and updates rows in `ws_options`.
"""

from typing import Any

import ws_config
from ws_admin.templates import render_admin_shell
from ws_includes.db import update_option, wsdb
from ws_includes.formatting import esc_attr, esc_html


def handle_options_all(
    method: str,
    form: dict[str, Any],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    notice = ""
    if method == "POST" and form.get("option_name"):
        opt_name = str(form.get("option_name", "")).strip()
        opt_val = str(form.get("option_value", ""))
        if opt_name:
            update_option(opt_name, opt_val)
            notice = f"Updated option '{opt_name}'."

    p = ws_config.WS_TABLE_PREFIX
    rows = wsdb.query(f"SELECT option_name, option_value, autoload FROM {p}options ORDER BY option_name ASC")
    table_rows = ""
    for r in rows:
        name = str(r["option_name"])
        val = str(r["option_value"] or "")
        short_val = val if len(val) <= 140 else val[:137] + "..."
        table_rows += (
            f"<tr>"
            f'<td class="mono"><strong>{esc_html(name)}</strong></td>'
            f'<td class="mono" style="word-break:break-all;">{esc_html(short_val)}</td>'
            f'<td><span class="ws-muted">{esc_html(str(r.get("autoload", "yes")))}</span></td>'
            f"</tr>"
        )

    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">All Settings (ws_options)</h1></div>
    <div class="ws-card" style="margin-bottom:20px;max-width:640px;">
      <h3 class="ws-card-title">Update Option Directly</h3>
      <form method="post" action="/ws-admin/options" style="display:grid;gap:12px;">
        <div class="ws-field"><label class="ws-label">Option Name</label><input class="ws-input mono" type="text" name="option_name" placeholder="blogdescription" required /></div>
        <div class="ws-field"><label class="ws-label">Option Value</label><input class="ws-input mono" type="text" name="option_value" /></div>
        <button type="submit" class="ws-btn ws-btn-primary" style="width:fit-content;">Save Option</button>
      </form>
    </div>
    <div class="ws-table-wrap">
      <table class="ws-table">
        <thead><tr><th>Option Name</th><th>Value</th><th>Autoload</th></tr></thead>
        <tbody>{table_rows}</tbody>
      </table>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("All Settings", "settings", body, current_user, notice=notice), {}
