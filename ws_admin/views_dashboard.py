"""
Workshop Smart Interactive Dashboard & Full Platform Activity Overview (`ws_admin/views_dashboard.py`).
"""

from __future__ import annotations

import json
import platform
import shutil
from typing import Any

import ws_config
from ws_admin.templates import render_admin_shell
from ws_compat.framework_bridge import (
    list_app_api_keys,
    list_collections,
    list_mounted_apps,
    list_webhooks,
)
from ws_compat.plugin_engine import list_plugins
from ws_compat.public_html_runtime import list_managed_services
from ws_compat.theme_engine import get_theme_fonts, list_themes
from ws_includes.db import get_option, wsdb
from ws_includes.db_dialects import SUPPORTED_DATABASES, is_driver_available
from ws_includes.db_manager import (
    audit_wordpress_parity,
    get_database_stats,
    list_tables_with_counts,
)
from ws_includes.formatting import esc_attr, esc_html, esc_url, format_date
from ws_includes.hooks import registry, ws_get_scheduled_events
from ws_includes.query import WS_Query


DASHBOARD_CSS = """
<style>
  .ws-dash-hero {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 62%, #0c4a6e 100%);
    color: #f8fafc;
    border-radius: 10px;
    padding: 24px 26px;
    margin-bottom: 20px;
    border: 1px solid rgba(148, 163, 184, 0.2);
  }
  .ws-dash-hero-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 20px;
    flex-wrap: wrap;
  }
  .ws-dash-brand {
    display: flex;
    align-items: center;
    gap: 18px;
    flex: 1;
    min-width: 280px;
  }
  .ws-dash-brand img {
    width: 66px;
    height: 66px;
    object-fit: contain;
    flex-shrink: 0;
    filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.5));
  }
  .ws-dash-brand h2 {
    margin: 0 0 4px;
    font-size: 20px;
    font-weight: 800;
    color: #ffffff;
    letter-spacing: -0.02em;
  }
  .ws-dash-sub {
    margin: 0;
    font-size: 13px;
    color: #cbd5e1;
    line-height: 1.5;
  }
  .ws-dash-meta-row {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    margin-top: 14px;
    padding-top: 12px;
    border-top: 1px solid rgba(255, 255, 255, 0.12);
    font-size: 12.5px;
    color: #cbd5e1;
  }
  .ws-dash-meta-row strong {
    color: #ffffff;
  }
  .ws-dash-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
    gap: 14px;
    margin-bottom: 20px;
  }
  .ws-dash-kpi {
    display: block;
    text-decoration: none;
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 15px 17px;
    color: inherit;
    transition: border-color 140ms ease, transform 140ms ease;
  }
  .ws-dash-kpi:hover {
    border-color: #0284c7;
    transform: translateY(-2px);
  }
  .ws-dash-kpi-label {
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748b;
  }
  .ws-dash-kpi-val {
    font-size: 24px;
    font-weight: 800;
    color: #0f172a;
    margin: 5px 0 3px;
    font-variant-numeric: tabular-nums;
  }
  .ws-dash-kpi-sub {
    font-size: 12px;
    color: #475569;
  }
  .ws-dash-analytics-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
    gap: 18px;
    margin-bottom: 20px;
  }
  .ws-dash-bar-row {
    display: grid;
    grid-template-columns: 140px minmax(0, 1fr) 54px;
    align-items: center;
    gap: 12px;
    padding: 6px 0;
    font-size: 12.8px;
  }
  .ws-dash-bar-track {
    height: 9px;
    background: #f1f5f9;
    border-radius: 5px;
    overflow: hidden;
  }
  .ws-dash-bar-fill {
    height: 100%;
    border-radius: 5px;
    background: #0284c7;
    transition: width 240ms ease;
  }
  .ws-dash-health-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 9px 0;
    border-bottom: 1px solid #f1f5f9;
    font-size: 13px;
  }
  .ws-dash-health-row:last-child {
    border-bottom: none;
  }
  .ws-dash-toolbar {
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 15px 18px;
    margin-bottom: 20px;
  }
  .ws-dash-toolbar-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 12px;
  }
  .ws-dash-search {
    flex: 1;
    min-width: 240px;
    padding: 8px 12px;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    font: inherit;
    font-size: 13.5px;
    background: #f8fafc;
  }
  .ws-dash-search:focus {
    outline: 2px solid rgba(2, 132, 199, 0.22);
    border-color: #0284c7;
    background: #ffffff;
  }
  .ws-dash-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .ws-dash-tab-btn {
    padding: 6px 12px;
    border-radius: 6px;
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    color: #334155;
    font: inherit;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
  }
  .ws-dash-tab-btn:hover {
    background: #e2e8f0;
  }
  .ws-dash-tab-btn.is-active {
    background: #0f172a;
    border-color: #0f172a;
    color: #ffffff;
  }
  .ws-dash-modules-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
    gap: 16px;
    margin-bottom: 22px;
  }
  .ws-dash-module-card {
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 17px 19px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 12px;
  }
  .ws-dash-module-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    padding-bottom: 10px;
    border-bottom: 1px solid #f1f5f9;
  }
  .ws-dash-module-title {
    margin: 0;
    font-size: 14.8px;
    font-weight: 700;
    color: #0f172a;
  }
  .ws-dash-module-stat {
    font-size: 12px;
    font-weight: 600;
    color: #0369a1;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .ws-dash-item-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .ws-dash-item-row {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
    padding-bottom: 7px;
    border-bottom: 1px solid #f8fafc;
    font-size: 12.8px;
  }
  .ws-dash-item-row:last-child {
    border-bottom: none;
    padding-bottom: 0;
  }
  .ws-dash-item-main {
    min-width: 0;
    flex: 1;
  }
  .ws-dash-item-main a {
    color: #0f172a;
    font-weight: 600;
    text-decoration: none;
  }
  .ws-dash-item-main a:hover {
    color: #0284c7;
    text-decoration: underline;
  }
  .ws-dash-item-sub {
    font-size: 11.8px;
    color: #64748b;
    margin-top: 2px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .ws-dash-item-time {
    font-size: 11.5px;
    color: #64748b;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .ws-dash-module-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 9px;
    border-top: 1px solid #f1f5f9;
    font-size: 12px;
  }
  .ws-dash-module-foot a {
    color: #0284c7;
    font-weight: 600;
    text-decoration: none;
  }
  .ws-dash-module-foot a:hover {
    text-decoration: underline;
  }
  .ws-dash-empty {
    display: none;
    text-align: center;
    padding: 24px;
    background: #ffffff;
    border: 1px dashed #cbd5e1;
    border-radius: 10px;
    color: #64748b;
    margin-bottom: 18px;
  }
  @media (max-width: 980px) {
    .ws-dash-analytics-grid {
      grid-template-columns: 1fr;
    }
  }
</style>
"""


DASHBOARD_JS = """
<script>
  (function() {
    var activeCat = 'all';
    var searchEl = document.getElementById('wsDashSearchInput');
    var clearEl = document.getElementById('wsDashResetBtn');
    var countEl = document.getElementById('wsDashFilterCount');
    var emptyEl = document.getElementById('wsDashEmpty');
    var tabBtns = document.querySelectorAll('.ws-dash-tab-btn');
    var feedRows = document.querySelectorAll('.ws-dash-feed-row');
    var modCards = document.querySelectorAll('.ws-dash-module-card');

    function updateDashboardFilters() {
      var q = (searchEl && searchEl.value ? searchEl.value : '').trim().toLowerCase();
      var visRows = 0;
      var visMods = 0;

      feedRows.forEach(function(row) {
        var cat = row.getAttribute('data-cat') || '';
        var txt = (row.textContent || '').toLowerCase();
        var ok = (activeCat === 'all' || cat === activeCat) && (!q || txt.indexOf(q) !== -1);
        row.style.display = ok ? '' : 'none';
        if (ok) visRows += 1;
      });

      modCards.forEach(function(card) {
        var cat = card.getAttribute('data-cat') || '';
        var txt = (card.textContent || '').toLowerCase();
        var ok = (activeCat === 'all' || cat === activeCat) && (!q || txt.indexOf(q) !== -1);
        card.style.display = ok ? '' : 'none';
        if (ok) visMods += 1;
      });

      if (countEl) {
        countEl.textContent = visMods + ' platform module(s) · ' + visRows + ' activity event(s) shown';
      }
      if (emptyEl) {
        emptyEl.style.display = (visRows === 0 && visMods === 0) ? 'block' : 'none';
      }
    }

    tabBtns.forEach(function(btn) {
      btn.addEventListener('click', function() {
        activeCat = btn.getAttribute('data-cat') || 'all';
        tabBtns.forEach(function(b) { b.classList.remove('is-active'); });
        btn.classList.add('is-active');
        updateDashboardFilters();
      });
    });

    if (searchEl) {
      searchEl.addEventListener('input', updateDashboardFilters);
    }
    if (clearEl) {
      clearEl.addEventListener('click', function() {
        if (searchEl) searchEl.value = '';
        activeCat = 'all';
        tabBtns.forEach(function(b) {
          b.classList.toggle('is-active', b.getAttribute('data-cat') === 'all');
        });
        updateDashboardFilters();
      });
    }
    updateDashboardFilters();
  })();
</script>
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
    revs_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='revision'")
    comments_app = _safe_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved='1'")
    comments_pend = _safe_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved='0'")
    comments_spam = _safe_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved='spam'")
    users_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}users")
    sessions_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}sessions")
    links_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}links")
    cat_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}term_taxonomy WHERE taxonomy='category'")
    tag_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}term_taxonomy WHERE taxonomy='post_tag'")
    baas_records_cnt = _safe_var(f"SELECT COUNT(*) FROM {p}app_records")

    recent_posts = WS_Query(post_type="post", post_status="any", posts_per_page=5).posts
    recent_pages = WS_Query(post_type="page", post_status="any", posts_per_page=5).posts
    recent_revs = _safe_query(
        f"SELECT ID, post_parent, post_title, post_modified FROM {p}posts WHERE post_type='revision' ORDER BY ID DESC LIMIT 4"
    )
    recent_media = _safe_query(
        f"SELECT ID, post_title, post_mime_type, guid, post_date FROM {p}posts WHERE post_type='attachment' ORDER BY ID DESC LIMIT 4"
    )
    recent_comments = _safe_query(
        f"""
        SELECT c.comment_ID, c.comment_author, c.comment_content, c.comment_approved, c.comment_date, po.post_title
        FROM {p}comments c LEFT JOIN {p}posts po ON c.comment_post_ID = po.ID
        ORDER BY c.comment_date DESC LIMIT 5
        """
    )
    top_terms = _safe_query(
        f"""
        SELECT t.term_id, t.name, t.slug, tt.taxonomy, tt.count
        FROM {p}term_taxonomy tt JOIN {p}terms t ON tt.term_id = t.term_id
        WHERE tt.taxonomy IN ('category', 'post_tag')
        ORDER BY tt.count DESC, t.term_id DESC LIMIT 6
        """
    )
    recent_users = _safe_query(
        f"SELECT ID, user_login, display_name, user_role, user_registered FROM {p}users ORDER BY ID DESC LIMIT 5"
    )
    recent_links = _safe_query(
        f"SELECT link_id, link_name, link_url, link_updated FROM {p}links ORDER BY link_id DESC LIMIT 4"
    )
    recent_baas_records = _safe_query(
        f"SELECT id, collection_slug, data_json, created_at, updated_at FROM {p}app_records ORDER BY id DESC LIMIT 5"
    )

    try:
        themes = list_themes()
    except Exception:
        themes = []
    try:
        plugins = list_plugins()
    except Exception:
        plugins = []
    try:
        fonts = get_theme_fonts()
    except Exception:
        fonts = []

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
    try:
        tables_summary = sorted(list_tables_with_counts(), key=lambda x: int(x.get("rows", 0)), reverse=True)[:5]
    except Exception:
        tables_summary = []

    ready_drivers = [key for key in SUPPORTED_DATABASES if is_driver_available(key)]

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
            ("Python", "python3"), ("Node", "node"), ("PHP", "php"),
            ("GCC", "gcc"), ("Go", "go"), ("Rust", "rustc"),
            ("Ruby", "ruby"), ("Perl", "perl"), ("Bun", "bun"),
        ) if shutil.which(cmd)
    ]

    # Build unified chronological activity feed across all platform subsystems
    timeline: list[dict[str, str]] = []

    for po in recent_posts:
        timeline.append({
            "cat": "publishing",
            "subsystem": "Posts",
            "title": str(po.get("post_title") or "Untitled Post"),
            "detail": f"Status: {str(po.get('post_status', 'draft')).title()}",
            "time": str(po.get("post_modified") or po.get("post_date") or ""),
            "href": f"/ws-admin/post?post={po['ID']}",
            "action_label": "Edit",
        })

    for pg in recent_pages:
        timeline.append({
            "cat": "publishing",
            "subsystem": "Pages",
            "title": str(pg.get("post_title") or "Untitled Page"),
            "detail": f"Page · {str(pg.get('post_status', 'publish')).title()}",
            "time": str(pg.get("post_modified") or pg.get("post_date") or ""),
            "href": f"/ws-admin/post?post={pg['ID']}",
            "action_label": "Edit",
        })

    for rev in recent_revs:
        timeline.append({
            "cat": "publishing",
            "subsystem": "Revisions",
            "title": f"Revision #{rev['ID']}: {rev.get('post_title') or 'Snapshot'}",
            "detail": f"Post #{rev.get('post_parent', 0)} history snapshot",
            "time": str(rev.get("post_modified") or ""),
            "href": f"/ws-admin/revision?post={rev.get('post_parent', 0)}",
            "action_label": "Compare",
        })

    for cm in recent_comments:
        st_txt = {"1": "Approved", "0": "Pending review", "spam": "Marked spam"}.get(str(cm.get("comment_approved", "")), str(cm.get("comment_approved", "")))
        snippet = str(cm.get("comment_content") or "")[:60]
        timeline.append({
            "cat": "comments-media",
            "subsystem": "Comments",
            "title": f"{cm.get('comment_author') or 'Visitor'} on {cm.get('post_title') or 'Post'}",
            "detail": f"{st_txt} · {snippet}",
            "time": str(cm.get("comment_date") or ""),
            "href": "/ws-admin/edit-comments",
            "action_label": "Moderate",
        })

    for md in recent_media:
        timeline.append({
            "cat": "comments-media",
            "subsystem": "Media",
            "title": str(md.get("post_title") or "Media File"),
            "detail": f"MIME: {md.get('post_mime_type') or 'file'}",
            "time": str(md.get("post_date") or ""),
            "href": f"/ws-admin/upload?item={md['ID']}",
            "action_label": "Inspect",
        })

    for app in mounted_apps[:4]:
        timeline.append({
            "cat": "studio",
            "subsystem": "Studio App",
            "title": str(app.get("name") or app.get("slug") or "App"),
            "detail": f"{str(app.get('framework', 'app')).upper()} · {app.get('mount_url', '')} · {app.get('status', 'active')}",
            "time": str(app.get("updated_at") or app.get("created_at") or "Active"),
            "href": "/ws-admin/app-studio",
            "action_label": "Manage",
        })

    for rec in recent_baas_records:
        try:
            parsed = json.loads(rec.get("data_json") or "{}")
            preview_keys = ", ".join(f"{k}={v}" for k, v in list(parsed.items())[:2]) if isinstance(parsed, dict) else str(parsed)[:50]
        except Exception:
            preview_keys = "JSON record"
        timeline.append({
            "cat": "studio",
            "subsystem": f"BaaS ({rec.get('collection_slug', '')})",
            "title": f"Record #{rec['id']} in {rec.get('collection_slug', '')}",
            "detail": preview_keys[:72] or "Stored record",
            "time": str(rec.get("updated_at") or rec.get("created_at") or ""),
            "href": f"/ws-admin/baas-models?collection={esc_attr(str(rec.get('collection_slug', '')))}",
            "action_label": "View",
        })

    for proj in pub_projects[:4]:
        timeline.append({
            "cat": "public-html",
            "subsystem": "Public html",
            "title": str(proj.get("name") or "Project"),
            "detail": f"{'Folder' if proj.get('is_dir') else 'File'} · {proj.get('size_kb', 0)} KB · {proj.get('url', '')}",
            "time": "Mounted",
            "href": f"/ws-admin/public-html?dir={esc_attr(str(proj.get('name', '')))}" if proj.get("is_dir") else "/ws-admin/public-html",
            "action_label": "Open",
        })

    for svc in managed_services[:3]:
        timeline.append({
            "cat": "public-html",
            "subsystem": "Runtime Service",
            "title": str(svc.get("name") or svc.get("id") or "Service"),
            "detail": f"Port {svc.get('port', '-')} · {'Running' if svc.get('running') else 'Stopped'}",
            "time": "Running" if svc.get("running") else "Stopped",
            "href": "/ws-admin/public-html?tab=runtime",
            "action_label": "Control",
        })

    for u in recent_users[:3]:
        timeline.append({
            "cat": "db-users",
            "subsystem": "Users",
            "title": f"{u.get('display_name') or u.get('user_login')} (@{u.get('user_login')})",
            "detail": f"Role: {str(u.get('user_role', 'subscriber')).title()}",
            "time": str(u.get("user_registered") or ""),
            "href": "/ws-admin/users",
            "action_label": "Manage",
        })

    for th in threat_logs[:3]:
        if isinstance(th, dict):
            timeline.append({
                "cat": "security-cron",
                "subsystem": "WAF Shield",
                "title": str(th.get("reason") or th.get("type") or "Security Event"),
                "detail": str(th.get("path") or th.get("detail") or "Request blocked by WAF"),
                "time": str(th.get("time") or th.get("timestamp") or "Logged"),
                "href": "/ws-admin/security",
                "action_label": "Inspect",
            })

    for cr in cron_events[:3]:
        timeline.append({
            "cat": "security-cron",
            "subsystem": "Cron Hook",
            "title": str(cr.get("hook") or "scheduled_task"),
            "detail": f"Schedule: {cr.get('schedule', 'hourly')}",
            "time": str(cr.get("next_run") or "Scheduled"),
            "href": "/ws-admin/cron",
            "action_label": "Run",
        })

    def _sort_key(ev: dict[str, str]) -> str:
        t = ev.get("time", "")
        return t if (len(t) >= 4 and t[0].isdigit()) else ""

    timeline.sort(key=_sort_key, reverse=True)

    return {
        "site_title": site_title,
        "active_theme": active_theme,
        "user_name": str(user.get("display_name") or user.get("user_login") or "Admin"),
        "user_role": str(user.get("role") or "administrator"),
        "posts_pub": posts_pub,
        "posts_draft": posts_draft,
        "pages_pub": pages_pub,
        "media_cnt": media_cnt,
        "revs_cnt": revs_cnt,
        "comments_app": comments_app,
        "comments_pend": comments_pend,
        "comments_spam": comments_spam,
        "users_cnt": users_cnt,
        "sessions_cnt": sessions_cnt,
        "links_cnt": links_cnt,
        "cat_cnt": cat_cnt,
        "tag_cnt": tag_cnt,
        "baas_records_cnt": baas_records_cnt,
        "recent_posts": recent_posts,
        "recent_pages": recent_pages,
        "recent_media": recent_media,
        "recent_comments": recent_comments,
        "top_terms": top_terms,
        "recent_users": recent_users,
        "recent_links": recent_links,
        "recent_baas_records": recent_baas_records,
        "themes": themes,
        "plugins": plugins,
        "active_plugins": sum(1 for pl in plugins if pl.get("active")),
        "fonts_cnt": len(fonts),
        "hooks_actions": len(registry.actions),
        "hooks_filters": len(registry.filters),
        "shortcodes_cnt": len(registry.shortcodes),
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
        "tables_summary": tables_summary,
        "ready_drivers": ready_drivers,
        "waf_enabled": bool(sec_cfg.get("waf_enabled", True)),
        "waf_mode": str(sec_cfg.get("firewall_mode") or "paranoid"),
        "threat_logs": threat_logs,
        "cron_events": cron_events,
        "detected_runtimes": detected_runtimes,
        "timeline": timeline[:24],
    }


def view_dashboard(user: dict[str, Any], notice: str = "", error: str = "") -> str:
    d = _collect_dashboard_data(user)
    db = d["db_stats"]
    par = d["parity"]

    # Proportional Activity Distribution Bar Data
    chart_metrics = [
        ("Published Posts", d["posts_pub"], "#0284c7"),
        ("Pages", d["pages_pub"], "#0ea5e9"),
        ("Media Assets", d["media_cnt"], "#0d9488"),
        ("Comments", d["comments_app"] + d["comments_pend"], "#d97706"),
        ("Plugins & Themes", len(d["plugins"]) + len(d["themes"]), "#6366f1"),
        ("Studio Apps & BaaS", len(d["mounted_apps"]) + len(d["collections"]) + d["baas_records_cnt"], "#2563eb"),
        ("Public html Projects", len(d["pub_projects"]) + len(d["managed_services"]), "#059669"),
        ("Database Tables", int(db.get("table_count", 0)), "#475569"),
    ]
    max_metric = max([v for _, v, _ in chart_metrics] + [1])
    bars_html = ""
    for label, val, color in chart_metrics:
        pct = min(100, max(4, round((val / max_metric) * 100))) if val > 0 else 0
        bars_html += f"""
        <div class="ws-dash-bar-row">
          <span style="color:#334155;font-weight:500;">{esc_html(label)}</span>
          <div class="ws-dash-bar-track">
            <div class="ws-dash-bar-fill" style="width:{pct}%;background:{color};"></div>
          </div>
          <span class="tabular-nums" style="text-align:right;font-weight:700;color:#0f172a;">{val}</span>
        </div>
        """

    # Timeline rows
    timeline_rows_html = ""
    for ev in d["timeline"]:
        t_raw = ev["time"]
        t_fmt = format_date(t_raw, "%Y-%m-%d %H:%M") if (len(t_raw) >= 10 and t_raw[0].isdigit()) else t_raw
        timeline_rows_html += f"""
        <tr class="ws-dash-feed-row" data-cat="{esc_attr(ev['cat'])}">
          <td><strong>{esc_html(ev['subsystem'])}</strong></td>
          <td>
            <div style="font-weight:600;"><a href="{esc_url(ev['href'])}" style="color:#0f172a;text-decoration:none;">{esc_html(ev['title'])}</a></div>
            <div class="ws-muted">{esc_html(ev['detail'])}</div>
          </td>
          <td class="tabular-nums" style="font-size:12px;color:#475569;white-space:nowrap;">{esc_html(t_fmt)}</td>
        </tr>
        """
    if not timeline_rows_html:
        timeline_rows_html = '<tr><td colspan="3" class="ws-muted" style="text-align:center;padding:20px;">No recent activity recorded yet.</td></tr>'

    # Per-Item Module Activity Cards (every platform subsystem represented)
    posts_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/post?post={po['ID']}'>{esc_html(po['post_title'])}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html(str(po['post_status']).title())} · Revisions tracked</div></div>"
        f"<span class='ws-dash-item-time'>{esc_html(format_date(po['post_modified'] or po['post_date'], '%m-%d'))}</span></li>"
        for po in d["recent_posts"][:4]
    ) or "<li class='ws-muted'>No posts created yet.</li>"

    pages_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/post?post={pg['ID']}'>{esc_html(pg['post_title'])}</a>"
        f"<div class='ws-dash-item-sub'>/{esc_html(pg.get('post_name') or '')} · {esc_html(str(pg['post_status']).title())}</div></div>"
        f"<span class='ws-dash-item-time'>{esc_html(format_date(pg['post_modified'] or pg['post_date'], '%m-%d'))}</span></li>"
        for pg in d["recent_pages"][:4]
    ) or "<li class='ws-muted'>No pages created yet.</li>"

    media_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/upload?item={m['ID']}'>{esc_html(m['post_title'])}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html(m.get('post_mime_type') or 'file')}</div></div>"
        f"<span class='ws-dash-item-time'>{esc_html(format_date(m['post_date'], '%m-%d'))}</span></li>"
        for m in d["recent_media"][:4]
    ) or "<li class='ws-muted'>No media uploads yet.</li>"

    comments_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/edit-comments'>{esc_html(c.get('comment_author') or 'Visitor')}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html(str(c.get('comment_content') or '')[:48])}</div></div>"
        f"<span class='ws-dash-item-time'>{'Approved' if c.get('comment_approved') == '1' else 'Pending' if c.get('comment_approved') == '0' else 'Spam'}</span></li>"
        for c in d["recent_comments"][:4]
    ) or "<li class='ws-muted'>No comments submitted yet.</li>"

    terms_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/edit-tags?taxonomy={esc_attr(t['taxonomy'])}'>{esc_html(t['name'])}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html('Category' if t['taxonomy'] == 'category' else 'Tag')} · slug: {esc_html(t['slug'])}</div></div>"
        f"<span class='ws-dash-item-time'>{t['count']} items</span></li>"
        for t in d["top_terms"][:4]
    ) or "<li class='ws-muted'>No categories or tags created yet.</li>"

    themes_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/themes'>{esc_html(t['name'])}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html(t.get('engine', 'block'))} · v{esc_html(t.get('version', '1.0'))}</div></div>"
        f"<span class='ws-dash-item-time'>{'Active' if t.get('active') else 'Ready'}</span></li>"
        for t in d["themes"][:4]
    ) or "<li class='ws-muted'>Default theme active.</li>"

    plugins_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/plugins'>{esc_html(pl['name'])}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html(pl.get('type', 'Python'))} · v{esc_html(pl.get('version', '1.0'))}</div></div>"
        f"<span class='ws-dash-item-time'>{'Active' if pl.get('active') else 'Inactive'}</span></li>"
        for pl in d["plugins"][:4]
    ) or "<li class='ws-muted'>No plugins installed yet. Add Python or PHP plugins anytime.</li>"

    studio_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/app-studio'>{esc_html(a['name'])}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html(str(a.get('framework', 'app')).upper())} · {esc_html(a.get('mount_url', ''))}</div></div>"
        f"<span class='ws-dash-item-time'>{esc_html(str(a.get('status', 'active')).title())}</span></li>"
        for a in d["mounted_apps"][:3]
    )
    if d["collections"]:
        studio_items += "".join(
            f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/baas-models?collection={esc_attr(c['slug'])}'>Model: {esc_html(c['label'])}</a>"
            f"<div class='ws-dash-item-sub'>/ws-json/app/v1/{esc_html(c['slug'])}</div></div>"
            f"<span class='ws-dash-item-time'>{c.get('record_count', 0)} rows</span></li>"
            for c in d["collections"][:2]
        )
    if not studio_items:
        studio_items = "<li class='ws-muted'>No mounted Studio apps or BaaS collections yet. Deploy 1-click blueprints in Studio.</li>"

    pub_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/public-html'>{esc_html(pr['name'])}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html(pr.get('url', ''))} · {pr.get('size_kb', 0)} KB</div></div>"
        f"<span class='ws-dash-item-time'>{'Folder' if pr.get('is_dir') else 'File'}</span></li>"
        for pr in d["pub_projects"][:4]
    ) or f"<li class='ws-muted'>Serving mode: {esc_html(d['pub_mode'])}. Add files or ZIP projects inside Public html.</li>"

    db_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/database?tab=browse&table={esc_attr(tb['name'])}'>{esc_html(tb['name'])}</a>"
        f"<div class='ws-dash-item-sub'>{esc_html(tb.get('group', 'Core'))} · {tb.get('columns', 0)} cols</div></div>"
        f"<span class='ws-dash-item-time'>{tb.get('rows', 0)} rows</span></li>"
        for tb in d["tables_summary"][:4]
    ) or "<li class='ws-muted'>Database schema ready.</li>"

    users_items = "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/users'>{esc_html(u.get('display_name') or u.get('user_login'))}</a>"
        f"<div class='ws-dash-item-sub'>@{esc_html(u['user_login'])} · {esc_html(str(u.get('user_role', 'subscriber')).title())}</div></div>"
        f"<span class='ws-dash-item-time'>{esc_html(format_date(u['user_registered'], '%m-%d'))}</span></li>"
        for u in d["recent_users"][:4]
    ) or "<li class='ws-muted'>No users found.</li>"

    sec_items = (
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/security'>Security Firewall (WAF)</a>"
        f"<div class='ws-dash-item-sub'>Mode: {esc_html(d['waf_mode'])} · Threat logs: {len(d['threat_logs'])}</div></div>"
        f"<span class='ws-dash-item-time'>{'Active' if d['waf_enabled'] else 'Paused'}</span></li>"
    )
    sec_items += "".join(
        f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/cron'>{esc_html(cr.get('hook', 'cron'))}</a>"
        f"<div class='ws-dash-item-sub'>Schedule: {esc_html(str(cr.get('schedule', 'hourly')))}</div></div>"
        f"<span class='ws-dash-item-time'>Cron</span></li>"
        for cr in d["cron_events"][:2]
    )
    if d["recent_links"]:
        sec_items += (
            f"<li class='ws-dash-item-row'><div class='ws-dash-item-main'><a href='/ws-admin/link-manager'>Links Manager</a>"
            f"<div class='ws-dash-item-sub'>Latest: {esc_html(d['recent_links'][0].get('link_name', ''))}</div></div>"
            f"<span class='ws-dash-item-time'>{d['links_cnt']} total</span></li>"
        )

    module_cards = [
        ("publishing", "Posts & Revisions", f"{d['posts_pub']} live · {d['posts_draft']} draft · {d['revs_cnt']} rev", posts_items, "Manage All Posts", "/ws-admin/edit"),
        ("publishing", "Pages", f"{d['pages_pub']} published", pages_items, "Manage Pages", "/ws-admin/edit?post_type=page"),
        ("comments-media", "Media Library", f"{d['media_cnt']} assets", media_items, "Open Library", "/ws-admin/upload"),
        ("comments-media", "Comments & Discussion", f"{d['comments_app']} approved · {d['comments_pend']} pending", comments_items, "Moderate Comments", "/ws-admin/edit-comments"),
        ("publishing", "Categories & Tags", f"{d['cat_cnt']} cats · {d['tag_cnt']} tags", terms_items, "Manage Taxonomies", "/ws-admin/edit-tags?taxonomy=category"),
        ("themes-plugins", "Appearance, Themes & FSE", f"Active: {d['active_theme']} ({len(d['themes'])})", themes_items, "Open Site Editor", "/ws-admin/site-editor"),
        ("themes-plugins", "Plugins & Hook Ecosystem", f"{d['active_plugins']}/{len(d['plugins'])} active · {d['hooks_actions']} actions", plugins_items, "Manage Plugins", "/ws-admin/plugins"),
        ("studio", "Studio: Apps, BaaS & API Keys", f"{len(d['mounted_apps'])} apps · {len(d['collections'])} models · {len(d['api_keys'])} keys", studio_items, "Open Studio", "/ws-admin/app-studio"),
        ("public-html", "Public html & Polyglot Runtimes", f"{len(d['pub_projects'])} projects · {len(d['managed_services'])} services", pub_items, "Open File Manager", "/ws-admin/public-html"),
        ("db-users", "Database Engine & Tables", f"{db['engine'].upper()} · {db['table_count']} tables · {par['parity_percent']}%", db_items, "Open Database Manager", "/ws-admin/database"),
        ("db-users", "Users & Active Sessions", f"{d['users_cnt']} users · {d['sessions_cnt']} sessions", users_items, "Manage Users", "/ws-admin/users"),
        ("security-cron", "Security WAF, Cron & Links", f"WAF {'ON' if d['waf_enabled'] else 'OFF'} · {len(d['cron_events'])} cron", sec_items, "Security & Cron", "/ws-admin/security"),
    ]

    module_cards_html = "".join(
        f"""
        <div class="ws-dash-module-card" data-cat="{esc_attr(cat)}">
          <div>
            <div class="ws-dash-module-head">
              <h4 class="ws-dash-module-title">{esc_html(title)}</h4>
              <span class="ws-dash-module-stat">{esc_html(stat)}</span>
            </div>
            <ul class="ws-dash-item-list" style="margin-top:10px;">
              {items_html}
            </ul>
          </div>
          <div class="ws-dash-module-foot">
            <a href="{esc_url(foot_href)}">{esc_html(foot_label)} →</a>
          </div>
        </div>
        """
        for cat, title, stat, items_html, foot_label, foot_href in module_cards
    )

    runtimes_txt = ", ".join(d["detected_runtimes"][:6]) or "Python 3"
    if len(d["detected_runtimes"]) > 6:
        runtimes_txt += f" +{len(d['detected_runtimes']) - 6} more"

    body = f"""{DASHBOARD_CSS}
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Dashboard</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Platform-Wide Activity Overview &amp; Real-Time Subsystem Summary</p>
      </div>
    </div>

    <section class="ws-dash-hero">
      <div class="ws-dash-hero-top">
        <div class="ws-dash-brand">
          <img src="/public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop CMS" />
          <div>
            <h2>{esc_html(d['site_title'])} — Platform Overview</h2>
            <p class="ws-dash-sub">
              Unified live overview of editorial publishing, themes, plugins, Studio apps, BaaS models,
              cPanel <code class="mono" style="color:#7dd3fc;">public_html</code> projects, databases, users, cron hooks, and security WAF.
            </p>
          </div>
        </div>
      </div>
      <div class="ws-dash-meta-row">
        <span>Signed In: <strong>{esc_html(d['user_name'])}</strong> ({esc_html(d['user_role'])})</span>
        <span aria-hidden="true">·</span>
        <span>Theme: <strong>{esc_html(d['active_theme'])}</strong></span>
        <span aria-hidden="true">·</span>
        <span>Database: <strong>{esc_html(db['engine'].upper())} ({par['parity_percent']}% WP Parity)</strong></span>
        <span aria-hidden="true">·</span>
        <span>Security WAF: <strong>{'Active (' + esc_html(d['waf_mode']) + ')' if d['waf_enabled'] else 'Paused'}</strong></span>
        <span aria-hidden="true">·</span>
        <span>Workshop <strong>v{esc_html(ws_config.WS_VERSION)}</strong> (Python {platform.python_version()})</span>
      </div>
    </section>

    <section class="ws-dash-kpi-grid" aria-label="Platform Totals">
      <a href="/ws-admin/edit" class="ws-dash-kpi">
        <div class="ws-dash-kpi-label">Posts &amp; Drafts</div>
        <div class="ws-dash-kpi-val">{d['posts_pub']}</div>
        <div class="ws-dash-kpi-sub">{d['posts_draft']} drafts · {d['cat_cnt']} cats · {d['tag_cnt']} tags</div>
      </a>
      <a href="/ws-admin/edit?post_type=page" class="ws-dash-kpi">
        <div class="ws-dash-kpi-label">Pages &amp; Media</div>
        <div class="ws-dash-kpi-val">{d['pages_pub']} / {d['media_cnt']}</div>
        <div class="ws-dash-kpi-sub">published pages · library assets</div>
      </a>
      <a href="/ws-admin/edit-comments" class="ws-dash-kpi">
        <div class="ws-dash-kpi-label">Comments &amp; Users</div>
        <div class="ws-dash-kpi-val">{d['comments_app']} / {d['users_cnt']}</div>
        <div class="ws-dash-kpi-sub">{d['comments_pend']} pending · {d['sessions_cnt']} active sessions</div>
      </a>
      <a href="/ws-admin/themes" class="ws-dash-kpi">
        <div class="ws-dash-kpi-label">Themes &amp; Plugins</div>
        <div class="ws-dash-kpi-val">{len(d['themes'])} / {d['active_plugins']}</div>
        <div class="ws-dash-kpi-sub">{len(d['plugins'])} installed · {d['fonts_cnt']} fonts · {d['hooks_actions']} hooks</div>
      </a>
      <a href="/ws-admin/app-studio" class="ws-dash-kpi">
        <div class="ws-dash-kpi-label">Studio &amp; Public html</div>
        <div class="ws-dash-kpi-val">{len(d['mounted_apps'])} / {len(d['pub_projects'])}</div>
        <div class="ws-dash-kpi-sub">{len(d['collections'])} BaaS models · {len(d['pub_domains'])} domain rules</div>
      </a>
      <a href="/ws-admin/database" class="ws-dash-kpi">
        <div class="ws-dash-kpi-label">Database &amp; Security</div>
        <div class="ws-dash-kpi-val">{db['table_count']} tbl</div>
        <div class="ws-dash-kpi-sub">{db['total_rows']} rows · {len(d['ready_drivers'])}/6 drivers · {len(d['cron_events'])} cron</div>
      </a>
    </section>

    <div class="ws-dash-analytics-grid">
      <section class="ws-card">
        <h3 class="ws-card-title">Platform Footprint &amp; Resource Distribution</h3>
        {bars_html}
      </section>

      <section class="ws-card">
        <h3 class="ws-card-title">System &amp; Infrastructure Readiness</h3>
        <div class="ws-dash-health-row">
          <span>Active Database Backend</span>
          <strong class="mono">{esc_html(db['engine'].upper())} · {esc_html(db.get('storage_size', '-'))}</strong>
        </div>
        <div class="ws-dash-health-row">
          <span>WordPress 12-Table Parity</span>
          <strong class="tabular-nums">{par['parity_percent']}% ({par.get('matched_tables', 12)}/{par.get('total_tables', 12)} tables)</strong>
        </div>
        <div class="ws-dash-health-row">
          <span>Multi-Dialect DB Drivers Ready</span>
          <strong class="tabular-nums">{len(d['ready_drivers'])} / 6 Engines</strong>
        </div>
        <div class="ws-dash-health-row">
          <span>Detected Polyglot Runtimes</span>
          <strong style="font-size:12.5px;">{esc_html(runtimes_txt)}</strong>
        </div>
        <div class="ws-dash-health-row">
          <span>Public html Hosting Mode</span>
          <strong class="mono">{esc_html(d['pub_mode'])}</strong>
        </div>
        <div class="ws-dash-health-row">
          <span>REST APIs &amp; Webhooks</span>
          <span><a href="/ws-json/ws/v2/" target="_blank" class="mono">/ws-json/ws/v2/</a> · {len(d['webhooks'])} hooks</span>
        </div>
      </section>
    </div>

    <section class="ws-dash-toolbar">
      <div class="ws-dash-toolbar-top">
        <input id="wsDashSearchInput" type="search" class="ws-dash-search" placeholder="Search all platform activities, posts, apps, projects, tables, users, or cron hooks..." />
        <button id="wsDashResetBtn" type="button" class="ws-btn">Reset</button>
        <span id="wsDashFilterCount" class="ws-muted" style="font-weight:600;"></span>
      </div>
      <div class="ws-dash-tabs" role="tablist" aria-label="Filter Platform Activities">
        <button type="button" class="ws-dash-tab-btn is-active" data-cat="all">All Activities</button>
        <button type="button" class="ws-dash-tab-btn" data-cat="publishing">Posts, Pages &amp; Taxonomies</button>
        <button type="button" class="ws-dash-tab-btn" data-cat="comments-media">Comments &amp; Media</button>
        <button type="button" class="ws-dash-tab-btn" data-cat="themes-plugins">Themes &amp; Plugins</button>
        <button type="button" class="ws-dash-tab-btn" data-cat="studio">Studio &amp; BaaS</button>
        <button type="button" class="ws-dash-tab-btn" data-cat="public-html">Public html &amp; Runtimes</button>
        <button type="button" class="ws-dash-tab-btn" data-cat="db-users">Database &amp; Users</button>
        <button type="button" class="ws-dash-tab-btn" data-cat="security-cron">Security, Cron &amp; Links</button>
      </div>
    </section>

    <div id="wsDashEmpty" class="ws-dash-empty">
      <strong>No matching platform activity found.</strong>
      <div class="ws-muted" style="margin-top:4px;">Try clearing your search or selecting All Activities.</div>
    </div>

    <section aria-label="Per-Module Live Activities">
      <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:12px;">
        <h3 style="margin:0;font-size:16px;font-weight:700;color:#0f172a;">Live Activity by Platform Item</h3>
        <span class="ws-muted">Every dashboard module with live entries and direct management links</span>
      </div>
      <div class="ws-dash-modules-grid">
        {module_cards_html}
      </div>
    </section>

    <section class="ws-card" style="margin-bottom:22px;">
      <h3 class="ws-card-title">Unified Recent Platform Activity Timeline</h3>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead>
            <tr>
              <th>Item / Module</th>
              <th>Activity Details</th>
              <th>Updated / State</th>
            </tr>
          </thead>
          <tbody>
            {timeline_rows_html}
          </tbody>
        </table>
      </div>
    </section>

    <div class="ws-grid-2">
      <section class="ws-card">
        <h3 class="ws-card-title">Quick Draft</h3>
        <form method="post" action="/ws-admin/">
          <input type="hidden" name="action" value="quick_draft" />
          <div class="ws-field">
            <label class="ws-label" for="qd_title">Title</label>
            <input id="qd_title" class="ws-input" type="text" name="post_title" placeholder="What's on your mind?" required />
          </div>
          <div class="ws-field">
            <label class="ws-label" for="qd_content">Content</label>
            <textarea id="qd_content" class="ws-textarea" name="content" rows="4" placeholder="Jot down your ideas..."></textarea>
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">Save Draft</button>
        </form>
      </section>

      <section class="ws-card">
        <h3 class="ws-card-title">At a Glance &amp; Platform Endpoints</h3>
        <div class="ws-dash-health-row">
          <span>Registered Hooks</span>
          <strong class="tabular-nums">{d['hooks_actions']} actions · {d['hooks_filters']} filters · {d['shortcodes_cnt']} shortcodes</strong>
        </div>
        <div class="ws-dash-health-row">
          <span>Active Sessions &amp; Users</span>
          <strong class="tabular-nums">{d['sessions_cnt']} session(s) · {d['users_cnt']} user(s)</strong>
        </div>
        <div class="ws-dash-health-row">
          <span>Installed Links &amp; Revisions</span>
          <strong class="tabular-nums">{d['links_cnt']} links · {d['revs_cnt']} revisions</strong>
        </div>
        <div class="ws-dash-health-row">
          <span>REST API (CMS / BaaS)</span>
          <span class="mono"><a href="/ws-json/ws/v2/" target="_blank">/ws-json/ws/v2/</a> · /ws-json/app/v1/</span>
        </div>
        <div class="ws-dash-health-row">
          <span>Syndication &amp; SEO</span>
          <span class="mono"><a href="/feed/" target="_blank">/feed/</a> · <a href="/sitemap.xml" target="_blank">/sitemap.xml</a></span>
        </div>
        <div class="ws-dash-health-row">
          <span>Platform Manual</span>
          <a href="/ws-admin/docs" style="color:#0284c7;font-weight:600;text-decoration:none;">Open Docs &amp; A–Z User Manual →</a>
        </div>
      </section>
    </div>
    {DASHBOARD_JS}
    """
    return render_admin_shell("Dashboard", "dashboard", body, user, notice, error, active_submenu="dashboard")
