"""
Workshop Site Health Debug Info (`ws_admin/site_health_info.py`).
Python equivalent of `wp-admin/site-health-info.php`.
"""

from typing import Any

from ws_admin.includes.class_ws_site_health import WS_Site_Health
from ws_admin.templates import render_admin_shell
from ws_includes.formatting import esc_html


def handle_site_health_info(current_user: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    info = WS_Site_Health.get_debug_info()
    sections = ""
    for section in info.values():
        rows = "".join(
            f'<tr><td style="width:240px;"><strong>{esc_html(k)}</strong></td><td class="mono">{esc_html(str(v))}</td></tr>'
            for k, v in section["fields"].items()
        )
        sections += f"""
        <div class="ws-card" style="margin-bottom:18px;">
          <h3 class="ws-card-title">{esc_html(section['label'])}</h3>
          <table class="ws-table"><tbody>{rows}</tbody></table>
        </div>
        """

    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Site Health — Info</h1>
      <a href="/ws-admin/site-health" class="ws-btn">← Health Status</a>
    </div>
    {sections}
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Site Health Info", "tools", body, current_user, active_submenu="site-health"), {}
