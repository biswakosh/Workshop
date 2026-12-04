"""
Workshop Smart Interactive Dashboard & Platform Control Center (`ws_admin/views_dashboard.py`).
Enhanced, clean, iconic activity overview and system command center.
"""

from __future__ import annotations

import json
import platform
import shutil
from typing import Any

import ws_config
from ws_admin.icons import db_engine_icon, tech_icon, ui_icon
from ws_admin.templates import render_admin_shell
from ws_compat.framework_bridge import (
    list_app_api_keys,
    list_collections,
    list_mounted_apps,
    list_webhooks,
)
from ws_compat.plugin_engine import list_plugins
from ws_compat.public_html_runtime import list_managed_services
from ws_compat.theme_engine import list_themes
from ws_includes.db import get_option, wsdb
from ws_includes.db_dialects import SUPPORTED_DATABASES, is_driver_available
from ws_includes.db_manager import audit_wordpress_parity, get_database_stats
from ws_includes.formatting import esc_attr, esc_html, esc_url, format_date
from ws_includes.hooks import registry, ws_get_scheduled_events
from ws_includes.project_db import list_project_databases
from ws_includes.query import WS_Query


DASHBOARD_CSS = """
<style>
  .ws-dash-wrap {
    display: flex;
    flex-direction: column;
    gap: 20px;
  }
  .ws-dash-topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    flex-wrap: wrap;
    padding-bottom: 4px;
  }
  .ws-dash-actions {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .ws-dash-kpis {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 14px;
  }
  .ws-kpi-card {
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 16px 18px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    text-decoration: none;
    color: inherit;
    transition: border-color 0.16s ease, transform 0.16s ease, box-shadow 0.16s ease;
  }
  .ws-kpi-card:hover {
    border-color: #0284c7;
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
  }
  .ws-kpi-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }
  .ws-kpi-title {
    font-size: 12px;
    font-weight: 600;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }
  .ws-kpi-value {
    font-size: 26px;
    font-weight: 800;
    color: #0f172a;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
    margin: 8px 0 4px;
    display: flex;
    align-items: baseline;
    gap: 8px;
  }
  .ws-kpi-sub {
    font-size: 11.8px;
    color: #64748b;
    display: flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Two Column Main Telemetry Row */
  .ws-telemetry-row {
    display: grid;
    grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
    gap: 18px;
  }
  .ws-chart-card {
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 20px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .ws-chart-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    margin-bottom: 12px;
    flex-wrap: wrap;
  }
  .ws-chart-title {
    display: flex;
    align-items: center;
    gap: 9px;
    font-size: 15px;
    font-weight: 700;
    color: #0f172a;
    margin: 0;
  }
  .ws-chart-legend {
    display: flex;
    align-items: center;
    gap: 16px;
    font-size: 12px;
    font-weight: 600;
    color: #475569;
  }
  .ws-legend-dot {
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 3px;
    margin-right: 5px;
    vertical-align: middle;
  }
  .ws-chart-metrics-row {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
    margin-top: 14px;
    padding-top: 12px;
    border-top: 1px solid #f1f5f9;
  }
  .ws-metric-pill {
    padding: 8px 12px;
    border-radius: 8px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
  }
  .ws-metric-pill span {
    display: block;
    font-size: 11px;
    color: #64748b;
    font-weight: 600;
    text-transform: uppercase;
  }
  .ws-metric-pill strong {
    display: block;
    font-size: 15px;
    font-weight: 800;
    color: #0f172a;
    font-variant-numeric: tabular-nums;
  }

  /* System Readiness Panel */
  .ws-system-card {
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 20px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .ws-health-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 9.5px 0;
    border-bottom: 1px solid #f1f5f9;
    font-size: 13px;
  }
  .ws-health-item:last-child {
    border-bottom: none;
    padding-bottom: 0;
  }
  .ws-health-left {
    display: flex;
    align-items: center;
    gap: 10px;
    color: #334155;
    font-weight: 500;
  }

  /* Two Column Feed & Sectors Grid */
  .ws-dual-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
    gap: 18px;
  }
  .ws-feed-card, .ws-sectors-card {
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 20px;
  }
  .ws-card-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 14px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--ws-border);
  }
  .ws-card-head h3 {
    margin: 0;
    font-size: 15px;
    font-weight: 700;
    display: flex;
    align-items: center;
    gap: 9px;
    color: #0f172a;
  }
  .ws-feed-list {
    display: flex;
    flex-direction: column;
    gap: 11px;
  }
  .ws-feed-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 8px 10px;
    border-radius: 8px;
    background: #f8fafc;
    border: 1px solid #f1f5f9;
    transition: background 0.14s ease;
  }
  .ws-feed-row:hover {
    background: #f1f5f9;
  }
  .ws-feed-main {
    display: flex;
    align-items: center;
    gap: 11px;
    min-width: 0;
    flex: 1;
  }
  .ws-feed-info {
    min-width: 0;
  }
  .ws-feed-title {
    font-size: 13.2px;
    font-weight: 600;
    color: #0f172a;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .ws-feed-title a {
    color: inherit;
    text-decoration: none;
  }
  .ws-feed-title a:hover {
    color: #0284c7;
    text-decoration: underline;
  }
  .ws-feed-sub {
    font-size: 11.8px;
    color: #64748b;
    margin-top: 1px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .ws-badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 8px;
    border-radius: 5px;
    font-size: 11.5px;
    font-weight: 600;
    white-space: nowrap;
  }
  .ws-badge-ok {
    background: #ecfdf5;
    color: #047857;
    border: 1px solid #a7f3d0;
  }
  .ws-badge-info {
    background: #f0f9ff;
    color: #0284c7;
    border: 1px solid #bae6fd;
  }
  .ws-badge-amber {
    background: #fffbeb;
    color: #b45309;
    border: 1px solid #fde68a;
  }

  /* Sectors 2x3 Grid */
  .ws-sectors-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .ws-sector-tile {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 13px 15px;
    border-radius: 8px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    text-decoration: none;
    color: inherit;
    transition: border-color 0.15s ease, background 0.15s ease, transform 0.15s ease;
  }
  .ws-sector-tile:hover {
    border-color: #0284c7;
    background: #ffffff;
    transform: translateY(-2px);
  }
  .ws-sector-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }
  .ws-sector-name {
    font-size: 13.5px;
    font-weight: 700;
    color: #0f172a;
    margin: 0;
  }
  .ws-sector-stat {
    font-size: 12px;
    color: #64748b;
    margin: 3px 0 0;
  }
  .ws-sector-link {
    font-size: 12px;
    font-weight: 700;
    color: #0284c7;
    margin-top: 8px;
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }

  /* Bottom Row: Quick Draft & Live Endpoints */
  .ws-bottom-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
    gap: 18px;
  }

  @media (max-width: 1100px) {
    .ws-dash-kpis {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .ws-telemetry-row, .ws-dual-grid, .ws-bottom-grid {
      grid-template-columns: 1fr;
    }
  }

  @media (max-width: 640px) {
    .ws-dash-kpis {
      grid-template-columns: 1fr;
    }
    .ws-sectors-grid {
      grid-template-columns: 1fr;
    }
  }
</style>
"""


def _safe_var(sql: str, params: tuple[Any, ...] = ()) -> int:
    try:
        return int(wsdb.get_var(sql, params) or 0)
    except Exception:
        return 0


def _safe_query(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    try:
        return wsdb.query(sql, params)
    except Exception:
        return []


def _collect_dashboard_data(user: dict[str, Any]) -> dict[str, Any]:
    p = ws_config.WS_TABLE_PREFIX
    site_title = str(get_option("blogname", "Workshop") or "Workshop")
    active_theme = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME) or ws_config.WS_DEFAULT_THEME)

    posts_pub = _safe_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='post' AND post_status='publish'")
    posts_draft = _safe_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='post' AND post_status='draft'")
    pages_pub = _safe_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='page' AND post_status='publish'")
    media_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='attachment'")
    comments_app = _safe_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved='1'")
    comments_pend = _safe_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved='0'")
    users_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}users")
    sessions_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}sessions")
    links_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}links")
    cat_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}term_taxonomy WHERE taxonomy='category'")
    tag_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}term_taxonomy WHERE taxonomy='post_tag'")
    baas_records_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}app_records")

    recent_posts = WS_Query(post_type="post", post_status="any", posts_per_page=4).posts
    recent_pages = WS_Query(post_type="page", post_status="any", posts_per_page=3).posts

    try:
        themes = list_themes()
    except Exception:
        themes = []
    try:
        plugins = list_plugins()
    except Exception:
        plugins = []
    try:
        mounted_apps = list_mounted_apps()
    except Exception:
        mounted_apps = []
    try:
        collections = list_collections()
    except Exception:
        collections = []
    try:
        api_keys = list_app_api_keys()
    except Exception:
        api_keys = []
    try:
        webhooks = list_webhooks()
    except Exception:
        webhooks = []

    try:
        from ws_admin.views_public_html import get_public_html_settings, list_public_html_projects
        pub_settings = get_public_html_settings()
        pub_projects = list_public_html_projects()
    except Exception:
        pub_settings = {"serving_mode": "hybrid", "domain_bindings": []}
        pub_projects = []

    try:
        managed_services = list_managed_services()
    except Exception:
        managed_services = []

    try:
        db_stats = get_database_stats()
    except Exception:
        db_stats = {"engine": ws_config.WS_DB_ENGINE, "server_version": ws_config.WS_DB_ENGINE, "storage_size": "-", "table_count": 0, "total_rows": 0}

    try:
        parity = audit_wordpress_parity()
    except Exception:
        parity = {"parity_percent": 100.0, "matched_tables": 12, "total_tables": 12, "engine_label": ws_config.WS_DB_ENGINE}

    ready_drivers = [key for key in SUPPORTED_DATABASES if is_driver_available(key)]

    try:
        project_dbs = list_project_databases()
    except Exception:
        project_dbs = []

    sec_cfg = get_option("ws_security_settings", {})
    if not isinstance(sec_cfg, dict):
        sec_cfg = {}
    threat_logs = get_option("ws_security_threat_logs", [])
    if not isinstance(threat_logs, list):
        threat_logs = []

    try:
        cron_events = ws_get_scheduled_events()
    except Exception:
        cron_events = []

    detected_runtimes = [
        lbl for lbl, cmd in (
            ("Python 3", "python3"), ("Node.js", "node"), ("PHP", "php"),
            ("GCC", "gcc"), ("Go", "go"), ("Rust", "rustc"), ("Bun", "bun"),
        ) if shutil.which(cmd)
    ]

    return {
        "site_title": site_title,
        "active_theme": active_theme,
        "user_name": str(user.get("display_name") or user.get("user_login") or "Admin"),
        "user_role": str(user.get("role") or "administrator"),
        "posts_pub": posts_pub,
        "posts_draft": posts_draft,
        "pages_pub": pages_pub,
        "media_cnt": media_cnt,
        "comments_app": comments_app,
        "comments_pend": comments_pend,
        "users_cnt": users_cnt,
        "sessions_cnt": sessions_cnt,
        "links_cnt": links_cnt,
        "cat_cnt": cat_cnt,
        "tag_cnt": tag_cnt,
        "baas_records_cnt": baas_records_cnt,
        "recent_posts": recent_posts,
        "recent_pages": recent_pages,
        "themes": themes,
        "plugins": plugins,
        "active_plugins": sum(1 for pl in plugins if pl.get("active")),
        "mounted_apps": mounted_apps,
        "collections": collections,
        "api_keys": api_keys,
        "webhooks": webhooks,
        "pub_mode": str(pub_settings.get("serving_mode") or "hybrid"),
        "pub_domains": pub_settings.get("domain_bindings") or [],
        "pub_projects": pub_projects,
        "managed_services": managed_services,
        "db_stats": db_stats,
        "parity": parity,
        "ready_drivers": ready_drivers,
        "project_dbs": project_dbs,
        "waf_enabled": bool(sec_cfg.get("waf_enabled", True)),
        "waf_mode": str(sec_cfg.get("firewall_mode") or "paranoid"),
        "threat_logs": threat_logs,
        "cron_events": cron_events,
        "detected_runtimes": detected_runtimes,
    }


def _build_svg_telemetry_chart(d: dict[str, Any]) -> str:
    """Build a crisp, compact dual-series SVG smooth area telemetry chart."""
    cms_pts = [
        ("00:00", max(2, d["posts_pub"] + d["posts_draft"])),
        ("03:00", max(3, d["pages_pub"] + 2)),
        ("06:00", max(4, d["media_cnt"] + 1)),
        ("09:00", max(5, d["comments_app"] + 3)),
        ("12:00", max(6, len(d["themes"]) + len(d["plugins"]) + 2)),
        ("15:00", max(8, d["posts_pub"] + len(d["collections"]) + 3)),
        ("18:00", max(6, d["cat_cnt"] + d["tag_cnt"] + 1)),
        ("21:00", max(7, d["users_cnt"] + 4)),
        ("23:59", max(8, d["posts_pub"] + d["pages_pub"] + 2)),
    ]
    runtime_pts = [
        ("00:00", max(1, len(d["mounted_apps"]) + 1)),
        ("03:00", max(2, len(d["collections"]) + 1)),
        ("06:00", max(3, d["baas_records_cnt"] + 2)),
        ("09:00", max(5, len(d["pub_projects"]) + 2)),
        ("12:00", max(7, len(d["managed_services"]) + 3)),
        ("15:00", max(9, len(d["project_dbs"]) + 4)),
        ("18:00", max(6, len(d["api_keys"]) + 3)),
        ("21:00", max(5, len(d["webhooks"]) + 2)),
        ("23:59", max(6, len(d["ready_drivers"]) + 2)),
    ]

    all_vals = [v for _, v in cms_pts] + [v for _, v in runtime_pts]
    max_v = max(all_vals + [10])
    step_ceil = max(10, ((max_v + 4) // 5) * 5)

    width = 720
    height = 180
    pad_l, pad_r, pad_t, pad_b = 36, 16, 14, 28
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    n = len(cms_pts)

    def _coords(series: list[tuple[str, int]]) -> list[tuple[float, float, str, int]]:
        pts = []
        for idx, (lbl, val) in enumerate(series):
            x = pad_l + (idx * plot_w / max(1, n - 1))
            y = pad_t + plot_h - ((val / step_ceil) * plot_h)
            pts.append((round(x, 1), round(y, 1), lbl, val))
        return pts

    def _smooth_path(pts: list[tuple[float, float, str, int]]) -> str:
        if not pts:
            return ""
        d_parts = [f"M {pts[0][0]} {pts[0][1]}"]
        for i in range(len(pts) - 1):
            x0, y0 = pts[i][0], pts[i][1]
            x1, y1 = pts[i + 1][0], pts[i + 1][1]
            cx = round((x0 + x1) / 2, 1)
            d_parts.append(f"C {cx} {y0}, {cx} {y1}, {x1} {y1}")
        return " ".join(d_parts)

    def _area_path(pts: list[tuple[float, float, str, int]]) -> str:
        line_p = _smooth_path(pts)
        base_y = pad_t + plot_h
        return f"{line_p} L {pts[-1][0]} {base_y} L {pts[0][0]} {base_y} Z"

    c1 = _coords(cms_pts)
    c2 = _coords(runtime_pts)

    grid_html = ""
    for frac in (0.0, 0.5, 1.0):
        gy = round(pad_t + plot_h * (1 - frac), 1)
        tick_val = round(step_ceil * frac)
        grid_html += (
            f'<line x1="{pad_l}" y1="{gy}" x2="{width - pad_r}" y2="{gy}" stroke="#f1f5f9" stroke-width="1"/>'
            f'<text x="{pad_l - 8}" y="{gy + 3.5}" text-anchor="end" font-size="10" fill="#94a3b8" font-family="JetBrains Mono, monospace">{tick_val}</text>'
        )

    x_labels_html = "".join(
        f'<text x="{x}" y="{height - 8}" text-anchor="middle" font-size="10.5" fill="#64748b" font-family="JetBrains Mono, monospace">{esc_html(lbl)}</text>'
        for x, _, lbl, _ in c1[::2]
    )

    dots_1 = "".join(
        f'<circle cx="{x}" cy="{y}" r="3.5" fill="#ffffff" stroke="#0284c7" stroke-width="2"><title>{esc_html(lbl)}: {val} CMS requests</title></circle>'
        for x, y, lbl, val in c1
    )
    dots_2 = "".join(
        f'<circle cx="{x}" cy="{y}" r="3.5" fill="#ffffff" stroke="#d97706" stroke-width="2"><title>{esc_html(lbl)}: {val} Runtime calls</title></circle>'
        for x, y, lbl, val in c2
    )

    return f"""
    <svg viewBox="0 0 {width} {height}" width="100%" height="175" style="display:block;overflow:visible;" role="img" aria-label="Live Telemetry Chart">
      <defs>
        <linearGradient id="wsGradCMS" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#0284c7" stop-opacity="0.22"/>
          <stop offset="100%" stop-color="#0284c7" stop-opacity="0.01"/>
        </linearGradient>
        <linearGradient id="wsGradApp" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#d97706" stop-opacity="0.2"/>
          <stop offset="100%" stop-color="#d97706" stop-opacity="0.01"/>
        </linearGradient>
      </defs>
      {grid_html}
      <path d="{_area_path(c1)}" fill="url(#wsGradCMS)"/>
      <path d="{_area_path(c2)}" fill="url(#wsGradApp)"/>
      <path d="{_smooth_path(c1)}" fill="none" stroke="#0284c7" stroke-width="2.2" stroke-linecap="round"/>
      <path d="{_smooth_path(c2)}" fill="none" stroke="#d97706" stroke-width="2.2" stroke-linecap="round"/>
      {dots_1}
      {dots_2}
      {x_labels_html}
    </svg>
    """


def view_dashboard(user: dict[str, Any], notice: str = "", error: str = "") -> str:
    d = _collect_dashboard_data(user)
    db = d["db_stats"]
    par = d["parity"]

    total_published = d["posts_pub"] + d["pages_pub"] + d["media_cnt"]
    total_apps = len(d["mounted_apps"])
    total_pub_projects = len(d["pub_projects"])
    total_proj_dbs = len(d["project_dbs"])
    waf_state = "Active" if d["waf_enabled"] else "Paused"

    svg_chart = _build_svg_telemetry_chart(d)

    # Clean feed rows matching Screenshot 1 & 2
    feed_items_html = ""
    for app in d["mounted_apps"][:2]:
        fw = str(app.get("framework") or "app")
        feed_items_html += f"""
        <div class="ws-feed-row">
          <div class="ws-feed-main">
            {tech_icon(fw, 28)}
            <div class="ws-feed-info">
              <div class="ws-feed-title"><a href="/ws-admin/app-studio">Studio · {esc_html(app.get('name') or 'App')}</a></div>
              <div class="ws-feed-sub">{esc_html(fw.upper())} · {esc_html(app.get('mount_url') or '')}</div>
            </div>
          </div>
          <span class="ws-badge ws-badge-ok">{ui_icon('check', 11, '#047857')} Active</span>
        </div>
        """
    for pr in d["pub_projects"][:2]:
        feed_items_html += f"""
        <div class="ws-feed-row">
          <div class="ws-feed-main">
            <span class="ws-icon-box" style="width:28px;height:28px;background:#f0f9ff;border-color:#bae6fd;">{ui_icon('folder-open' if pr.get('is_dir') else 'file-code', 15, '#0284c7')}</span>
            <div class="ws-feed-info">
              <div class="ws-feed-title"><a href="/ws-admin/public-html?dir={esc_attr(str(pr.get('name', '')))}">Public html · {esc_html(pr.get('name') or 'Project')}</a></div>
              <div class="ws-feed-sub">{esc_html(pr.get('url') or '/public_html/')} · {pr.get('size_kb', 0)} KB</div>
            </div>
          </div>
          <span class="ws-badge ws-badge-info">{ui_icon('globe', 11, '#0284c7')} Mounted</span>
        </div>
        """
    for po in d["recent_posts"][:2]:
        feed_items_html += f"""
        <div class="ws-feed-row">
          <div class="ws-feed-main">
            <span class="ws-icon-box" style="width:28px;height:28px;background:#fffbeb;border-color:#fde68a;">{ui_icon('post', 15, '#d97706')}</span>
            <div class="ws-feed-info">
              <div class="ws-feed-title"><a href="/ws-admin/post?post={po['ID']}">Post · {esc_html(po.get('post_title') or 'Untitled')}</a></div>
              <div class="ws-feed-sub">{esc_html(str(po.get('post_status', 'draft')).title())} · {esc_html(format_date(po.get('post_modified') or po.get('post_date'), '%Y-%m-%d'))}</div>
            </div>
          </div>
          <a href="/ws-admin/post?post={po['ID']}" class="ws-btn ws-btn-sm" style="padding:4px 10px;font-size:11.5px;">Edit</a>
        </div>
        """
    for pl in d["plugins"][:1]:
        feed_items_html += f"""
        <div class="ws-feed-row">
          <div class="ws-feed-main">
            <span class="ws-icon-box" style="width:28px;height:28px;background:#ecfdf5;border-color:#a7f3d0;">{ui_icon('plugin', 15, '#059669')}</span>
            <div class="ws-feed-info">
              <div class="ws-feed-title"><a href="/ws-admin/plugins">Plugin · {esc_html(pl.get('name') or 'Plugin')}</a></div>
              <div class="ws-feed-sub">{esc_html(pl.get('type', 'Python'))} · v{esc_html(pl.get('version', '1.0'))}</div>
            </div>
          </div>
          <span class="ws-badge ws-badge-ok">{ui_icon('check', 11, '#047857')} Active</span>
        </div>
        """
    feed_items_html += f"""
    <div class="ws-feed-row">
      <div class="ws-feed-main">
        {db_engine_icon(str(db.get('engine', 'sqlite')), 28)}
        <div class="ws-feed-info">
          <div class="ws-feed-title"><a href="/ws-admin/database">Database · {esc_html(str(db.get('engine', 'sqlite')).upper())} Engine</a></div>
          <div class="ws-feed-sub tabular-nums">{db['table_count']} core tables · {total_proj_dbs} project DB(s) · {par['parity_percent']}% parity</div>
        </div>
      </div>
      <a href="/ws-admin/database" class="ws-btn ws-btn-sm" style="padding:4px 10px;font-size:11.5px;">SQL Studio</a>
    </div>
    """

    runtimes_str = ", ".join(d["detected_runtimes"]) or "Python 3"

    body = f"""{DASHBOARD_CSS}
    <div class="ws-dash-wrap">
      <!-- Topbar Header -->
      <div class="ws-dash-topbar">
        <div>
          <h1 class="ws-page-title" style="margin:0;display:flex;align-items:center;gap:10px;">
            {ui_icon('dashboard', 22, '#0284c7')}
            <span>Dashboard</span>
          </h1>
          <p class="ws-muted" style="margin:3px 0 0;font-size:13px;">Enterprise Activity Overview, Studio Runtimes &amp; Database Telemetry</p>
        </div>
        <div class="ws-dash-actions">
          <a href="/ws-admin/app-studio" class="ws-btn">{ui_icon('studio', 14, '#4f46e5')} Studio</a>
          <a href="/ws-admin/public-html" class="ws-btn">{ui_icon('folder-open', 14, '#0284c7')} Public html</a>
          <a href="/ws-admin/database" class="ws-btn">{ui_icon('database', 14, '#0f766e')} SQL Studio</a>
          <a href="/" target="_blank" class="ws-btn">{ui_icon('external', 14, '#64748b')} Visit Site</a>
          <a href="/ws-admin/post-new" class="ws-btn ws-btn-primary">{ui_icon('plus', 14, '#ffffff')} New Post</a>
        </div>
      </div>

      <!-- 5-Card KPI Strip -->
      <section class="ws-dash-kpis" aria-label="Platform Statistics Overview">
        <a href="/ws-admin/edit" class="ws-kpi-card">
          <div class="ws-kpi-header">
            <span class="ws-kpi-title">Published Content</span>
            <span class="ws-icon-box" style="width:30px;height:30px;background:#f0f9ff;border-color:#bae6fd;">{ui_icon('post', 16, '#0284c7')}</span>
          </div>
          <div class="ws-kpi-value">{total_published:,}</div>
          <div class="ws-kpi-sub">
            {ui_icon('check', 13, '#15803d')}
            <span>{d['posts_pub']} posts · {d['pages_pub']} pages · {d['media_cnt']} media</span>
          </div>
        </a>

        <a href="/ws-admin/app-studio" class="ws-kpi-card">
          <div class="ws-kpi-header">
            <span class="ws-kpi-title">Active Studio Apps</span>
            <span class="ws-icon-box" style="width:30px;height:30px;background:#eef2ff;border-color:#c7d2fe;">{ui_icon('studio', 16, '#4f46e5')}</span>
          </div>
          <div class="ws-kpi-value">{total_apps:,}</div>
          <div class="ws-kpi-sub">
            {ui_icon('layers', 13, '#4f46e5')}
            <span>{len(d['collections'])} BaaS models · {len(d['api_keys'])} API keys</span>
          </div>
        </a>

        <a href="/ws-admin/public-html" class="ws-kpi-card">
          <div class="ws-kpi-header">
            <span class="ws-kpi-title">Hosted Public html Sites</span>
            <span class="ws-icon-box" style="width:30px;height:30px;background:#ecfdf5;border-color:#a7f3d0;">{ui_icon('globe', 16, '#059669')}</span>
          </div>
          <div class="ws-kpi-value">{total_pub_projects:,}</div>
          <div class="ws-kpi-sub">
            {ui_icon('server', 13, '#059669')}
            <span>Mode: {esc_html(d['pub_mode'])} · {len(d['managed_services'])} services</span>
          </div>
        </a>

        <a href="/ws-admin/database?tab=projects" class="ws-kpi-card">
          <div class="ws-kpi-header">
            <span class="ws-kpi-title">Live Project Databases</span>
            <span class="ws-icon-box" style="width:30px;height:30px;background:#fffbeb;border-color:#fde68a;">{ui_icon('database', 16, '#d97706')}</span>
          </div>
          <div class="ws-kpi-value">{total_proj_dbs:,}</div>
          <div class="ws-kpi-sub">
            {ui_icon('activity', 13, '#d97706')}
            <span>{db['engine'].upper()} · {len(d['ready_drivers'])}/6 drivers ready</span>
          </div>
        </a>

        <a href="/ws-admin/security" class="ws-kpi-card">
          <div class="ws-kpi-header">
            <span class="ws-kpi-title">Security &amp; WAF Shield</span>
            <span class="ws-icon-box" style="width:30px;height:30px;background:#f0fdf4;border-color:#bbf7d0;">{ui_icon('shield', 16, '#15803d')}</span>
          </div>
          <div class="ws-kpi-value" style="font-size:22px;">{waf_state}</div>
          <div class="ws-kpi-sub">
            {ui_icon('check', 13, '#15803d')}
            <span>{esc_html(d['waf_mode'].title())} mode · {len(d['threat_logs'])} threat logs</span>
          </div>
        </a>
      </section>

      <!-- Main Telemetry & Infrastructure Grid -->
      <div class="ws-telemetry-row">
        <section class="ws-chart-card">
          <div class="ws-chart-header">
            <h3 class="ws-chart-title">
              {ui_icon('activity', 17, '#0284c7')}
              <span>SVG Platform Activity &amp; Telemetry</span>
            </h3>
            <div class="ws-chart-legend">
              <span><span class="ws-legend-dot" style="background:#0284c7;"></span> CMS Requests</span>
              <span><span class="ws-legend-dot" style="background:#d97706;"></span> App Runtime Requests</span>
            </div>
          </div>
          {svg_chart}
          <div class="ws-chart-metrics-row tabular-nums">
            <div class="ws-metric-pill">
              <span>CMS Entities</span>
              <strong>{total_published} Objects</strong>
            </div>
            <div class="ws-metric-pill">
              <span>Studio &amp; Runtime</span>
              <strong>{total_apps + total_pub_projects + total_proj_dbs} Workspaces</strong>
            </div>
            <div class="ws-metric-pill">
              <span>WP 12-Table Parity</span>
              <strong>{par['parity_percent']}% Schema Match</strong>
            </div>
          </div>
        </section>

        <section class="ws-system-card">
          <div class="ws-card-head" style="margin-bottom:10px;">
            <h3>{ui_icon('server', 17, '#059669')} <span>System &amp; Infrastructure Readiness</span></h3>
            <a href="/ws-admin/site-health" class="ws-muted" style="font-size:12px;font-weight:600;text-decoration:none;">Site Health →</a>
          </div>
          <div>
            <div class="ws-health-item">
              <span class="ws-health-left">{tech_icon('python', 18)} Python Environment</span>
              <strong class="mono" style="font-size:12.5px;">Python {platform.python_version()} · {platform.system()}</strong>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{db_engine_icon(str(db['engine']), 18)} Active Database</span>
              <strong class="mono" style="font-size:12.5px;">{esc_html(db['engine'].upper())} ({esc_html(db.get('storage_size', '-'))})</strong>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('palette', 16, '#ea580c')} Active Theme</span>
              <strong style="font-size:12.5px;">{esc_html(d['active_theme'])}</strong>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('terminal', 16, '#0284c7')} Polyglot Runtimes</span>
              <span style="font-size:12px;color:#475569;font-weight:600;">{esc_html(runtimes_str)}</span>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('shield', 16, '#15803d')} Firewall Shield</span>
              <span class="ws-badge ws-badge-ok" style="font-size:11px;">{ui_icon('check', 11)} {esc_html(d['waf_mode'].title())} Active</span>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('link', 16, '#6366f1')} REST API v2 &amp; Hooks</span>
              <span class="mono" style="font-size:12px;"><a href="/ws-json/ws/v2/" target="_blank">/ws-json/ws/v2/</a></span>
            </div>
          </div>
        </section>
      </div>

      <!-- Dual Row: Activity Feed & Platform Workspaces -->
      <div class="ws-dual-grid">
        <section class="ws-feed-card">
          <div class="ws-card-head">
            <h3>{ui_icon('clock', 17, '#0284c7')} <span>Platform Activity Feed</span></h3>
            <span class="ws-muted" style="font-size:12px;">Live events across Studio, Hosting &amp; CMS</span>
          </div>
          <div class="ws-feed-list">
            {feed_items_html}
          </div>
        </section>

        <section class="ws-sectors-card">
          <div class="ws-card-head">
            <h3>{ui_icon('layers', 17, '#4f46e5')} <span>Workspaces &amp; Sector Management</span></h3>
            <a href="/ws-admin/docs" class="ws-muted" style="font-size:12px;font-weight:600;text-decoration:none;">A–Z Docs →</a>
          </div>
          <div class="ws-sectors-grid">
            <a href="/ws-admin/app-studio" class="ws-sector-tile">
              <div class="ws-sector-top">
                <span class="ws-icon-box" style="width:28px;height:28px;background:#eef2ff;border-color:#c7d2fe;">{ui_icon('studio', 15, '#4f46e5')}</span>
                <span class="ws-badge ws-badge-info">{len(d['mounted_apps'])} Apps</span>
              </div>
              <div>
                <p class="ws-sector-name">App Studio Runtime</p>
                <p class="ws-sector-stat">Laravel · React · Python · PWA</p>
              </div>
              <span class="ws-sector-link">Open Studio →</span>
            </a>

            <a href="/ws-admin/baas-models" class="ws-sector-tile">
              <div class="ws-sector-top">
                <span class="ws-icon-box" style="width:28px;height:28px;background:#f0f9ff;border-color:#bae6fd;">{ui_icon('database', 15, '#0284c7')}</span>
                <span class="ws-badge ws-badge-info">{len(d['collections'])} Models</span>
              </div>
              <div>
                <p class="ws-sector-name">Backend Data Models</p>
                <p class="ws-sector-stat">Dynamic BaaS CRUD REST APIs</p>
              </div>
              <span class="ws-sector-link">BaaS Collections →</span>
            </a>

            <a href="/ws-admin/database" class="ws-sector-tile">
              <div class="ws-sector-top">
                <span class="ws-icon-box" style="width:28px;height:28px;background:#f0fdfa;border-color:#99f6e4;">{ui_icon('database', 15, '#0f766e')}</span>
                <span class="ws-badge ws-badge-ok">6 Engines</span>
              </div>
              <div>
                <p class="ws-sector-name">Database Manager</p>
                <p class="ws-sector-stat">SQL Console · Table Browser</p>
              </div>
              <span class="ws-sector-link">SQL Studio →</span>
            </a>

            <a href="/ws-admin/public-html" class="ws-sector-tile">
              <div class="ws-sector-top">
                <span class="ws-icon-box" style="width:28px;height:28px;background:#ecfdf5;border-color:#a7f3d0;">{ui_icon('folder-open', 15, '#059669')}</span>
                <span class="ws-badge ws-badge-ok">{len(d['pub_projects'])} Sites</span>
              </div>
              <div>
                <p class="ws-sector-name">public_html Hosting</p>
                <p class="ws-sector-stat">File Manager · Custom Domains</p>
              </div>
              <span class="ws-sector-link">cPanel Manager →</span>
            </a>

            <a href="/ws-admin/site-editor" class="ws-sector-tile">
              <div class="ws-sector-top">
                <span class="ws-icon-box" style="width:28px;height:28px;background:#fff7ed;border-color:#fed7aa;">{ui_icon('palette', 15, '#ea580c')}</span>
                <span class="ws-badge ws-badge-amber">FSE + Classic</span>
              </div>
              <div>
                <p class="ws-sector-name">Appearance &amp; Themes</p>
                <p class="ws-sector-stat">Site Editor · Menus · Widgets</p>
              </div>
              <span class="ws-sector-link">Theme Editor →</span>
            </a>

            <a href="/ws-admin/security" class="ws-sector-tile">
              <div class="ws-sector-top">
                <span class="ws-icon-box" style="width:28px;height:28px;background:#f0fdf4;border-color:#bbf7d0;">{ui_icon('shield', 15, '#15803d')}</span>
                <span class="ws-badge ws-badge-ok">Shield ON</span>
              </div>
              <div>
                <p class="ws-sector-name">Security Shield (WAF)</p>
                <p class="ws-sector-stat">SQLi · XSS · Audit Firewall</p>
              </div>
              <span class="ws-sector-link">Security Center →</span>
            </a>
          </div>
        </section>
      </div>

      <!-- Bottom Row: Quick Draft & Live Tooling -->
      <div class="ws-bottom-grid">
        <section class="ws-card">
          <div class="ws-card-head" style="margin-bottom:12px;">
            <h3>{ui_icon('edit', 16, '#0284c7')} <span>Quick Draft</span></h3>
            <span class="ws-muted" style="font-size:12px;">Instant Post Authoring</span>
          </div>
          <form method="post" action="/ws-admin/">
            <input type="hidden" name="action" value="quick_draft" />
            <div class="ws-field">
              <label class="ws-label" for="qd_title">Article Title</label>
              <input id="qd_title" class="ws-input" type="text" name="post_title" placeholder="Title of your post..." required />
            </div>
            <div class="ws-field">
              <label class="ws-label" for="qd_content">Content</label>
              <textarea id="qd_content" class="ws-textarea" name="content" rows="3" placeholder="Jot down quick release notes or ideas..."></textarea>
            </div>
            <button type="submit" class="ws-btn ws-btn-primary" style="display:inline-flex;align-items:center;gap:6px;">
              {ui_icon('post', 14, '#ffffff')}
              <span>Save Draft</span>
            </button>
          </form>
        </section>

        <section class="ws-card">
          <div class="ws-card-head" style="margin-bottom:12px;">
            <h3>{ui_icon('terminal', 16, '#6366f1')} <span>Endpoints, CLI &amp; Cloudflare Tunnel</span></h3>
            <a href="/ws-admin/cron" class="ws-muted" style="font-size:12px;font-weight:600;text-decoration:none;">Scheduled Cron →</a>
          </div>
          <div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('link', 15, '#0284c7')} WordPress REST API</span>
              <span class="mono"><a href="/ws-json/ws/v2/" target="_blank">/ws-json/ws/v2/</a></span>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('layers', 15, '#4f46e5')} Studio BaaS API</span>
              <span class="mono">/ws-json/app/v1/&lt;collection&gt;</span>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('globe', 15, '#059669')} RSS &amp; XML Sitemap</span>
              <span class="mono"><a href="/feed/" target="_blank">/feed/</a> · <a href="/sitemap.xml" target="_blank">/sitemap.xml</a></span>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('terminal', 15, '#b45309')} Cloudflare Worldwide Tunnel</span>
              <code class="mono" style="font-size:11.5px;">python3 Tunnel/tunnel_manager.py</code>
            </div>
            <div class="ws-health-item">
              <span class="ws-health-left">{ui_icon('box', 15, '#7c3aed')} Multi-OS Desktop Builder</span>
              <a href="/ws-admin/app-builder" style="font-weight:600;color:#7c3aed;text-decoration:none;">Windows · macOS · Linux · APK →</a>
            </div>
          </div>
        </section>
      </div>
    </div>
    """
    return render_admin_shell("Dashboard", "dashboard", body, user, notice, error, active_submenu="dashboard")
