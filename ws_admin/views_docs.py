"""
Workshop Platform Documentation, Dynamic Feature Locator & A-to-Z User Manual (`ws_admin/views_docs.py`).
"""

from __future__ import annotations

import platform
import shutil
from pathlib import Path
from typing import Any

import ws_config
from ws_admin.templates import render_admin_shell
from ws_compat.framework_bridge import (
    ENTERPRISE_BLUEPRINTS,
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
from ws_includes.db_manager import audit_wordpress_parity, get_database_stats
from ws_includes.formatting import esc_attr, esc_html, esc_url
from ws_includes.hooks import registry, ws_get_scheduled_events


DOCS_CSS = """
<style>
  .ws-docs-hero {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 58%, #0c4a6e 100%);
    color: #f8fafc;
    border-radius: 12px;
    padding: 26px 28px;
    margin-bottom: 20px;
    border: 1px solid rgba(148, 163, 184, 0.22);
    box-shadow: 0 10px 28px rgba(15, 23, 42, 0.14);
  }
  .ws-docs-hero-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 20px;
    flex-wrap: wrap;
  }
  .ws-docs-hero-brand {
    display: flex;
    align-items: center;
    gap: 18px;
    max-width: 780px;
  }
  .ws-docs-hero-brand img {
    width: 68px;
    height: 68px;
    object-fit: contain;
    flex-shrink: 0;
    filter: drop-shadow(0 0 14px rgba(56, 189, 248, 0.55));
  }
  .ws-docs-hero h2 {
    margin: 0 0 6px;
    font-size: 22px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #ffffff;
  }
  .ws-docs-hero p {
    margin: 0;
    color: #cbd5e1;
    font-size: 13.8px;
    line-height: 1.6;
  }
  .ws-docs-meta-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 16px;
    padding-top: 14px;
    border-top: 1px solid rgba(255, 255, 255, 0.12);
  }
  .ws-docs-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 10px;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.09);
    border: 1px solid rgba(255, 255, 255, 0.14);
    font-size: 12px;
    color: #e2e8f0;
  }
  .ws-docs-chip strong { color: #ffffff; }
  .ws-docs-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 14px;
    margin-bottom: 20px;
  }
  .ws-docs-kpi {
    display: block;
    text-decoration: none;
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 15px 16px;
    color: inherit;
    transition: border-color 140ms ease, transform 140ms ease, box-shadow 140ms ease;
  }
  .ws-docs-kpi:hover {
    border-color: #0284c7;
    transform: translateY(-2px);
    box-shadow: 0 6px 18px rgba(15, 23, 42, 0.07);
  }
  .ws-docs-kpi-label {
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748b;
  }
  .ws-docs-kpi-val {
    font-size: 22px;
    font-weight: 800;
    color: #0f172a;
    margin: 5px 0 3px;
    font-variant-numeric: tabular-nums;
  }
  .ws-docs-kpi-sub {
    font-size: 12px;
    color: #475569;
  }
  .ws-docs-toolbar {
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 16px 18px;
    margin-bottom: 22px;
  }
  .ws-docs-search-row {
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
    margin-bottom: 12px;
  }
  .ws-docs-search-input {
    flex: 1;
    min-width: 240px;
    padding: 9px 13px;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    font: inherit;
    font-size: 13.5px;
    background: #f8fafc;
  }
  .ws-docs-search-input:focus {
    outline: 2px solid rgba(2, 132, 199, 0.25);
    border-color: #0284c7;
    background: #ffffff;
  }
  .ws-docs-filter-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    align-items: center;
  }
  .ws-docs-filter-btn {
    padding: 6px 12px;
    border-radius: 7px;
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    color: #334155;
    font: inherit;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    transition: background 120ms ease, color 120ms ease, border-color 120ms ease;
  }
  .ws-docs-filter-btn:hover {
    background: #e2e8f0;
  }
  .ws-docs-filter-btn.is-active {
    background: #0f172a;
    border-color: #0f172a;
    color: #ffffff;
  }
  .ws-docs-layout {
    display: grid;
    grid-template-columns: 264px minmax(0, 1fr);
    gap: 22px;
    align-items: start;
  }
  .ws-docs-toc {
    position: sticky;
    top: 68px;
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 15px;
    max-height: calc(100vh - 90px);
    overflow-y: auto;
  }
  .ws-docs-toc-title {
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #64748b;
    margin: 0 0 10px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--ws-border);
  }
  .ws-docs-toc-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .ws-docs-toc-link {
    display: block;
    padding: 6px 9px;
    border-radius: 6px;
    text-decoration: none;
    color: #334155;
    font-size: 12.6px;
    font-weight: 500;
    line-height: 1.35;
  }
  .ws-docs-toc-link:hover {
    background: #f1f5f9;
    color: #0f172a;
  }
  .ws-docs-section {
    margin-bottom: 24px;
    scroll-margin-top: 72px;
  }
  .ws-docs-chapter {
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    padding: 22px 24px;
    margin-bottom: 18px;
    scroll-margin-top: 72px;
  }
  .ws-docs-chapter-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
    padding-bottom: 13px;
    margin-bottom: 14px;
    border-bottom: 1px solid var(--ws-border);
  }
  .ws-docs-chapter-num {
    display: inline-block;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #0369a1;
    background: #e0f2fe;
    padding: 3px 8px;
    border-radius: 5px;
    margin-bottom: 6px;
  }
  .ws-docs-chapter h3 {
    margin: 0;
    font-size: 17.5px;
    font-weight: 700;
    color: #0f172a;
  }
  .ws-docs-live-note {
    background: #f8fafc;
    border-left: 3px solid #0284c7;
    padding: 9px 13px;
    border-radius: 0 6px 6px 0;
    font-size: 13px;
    color: #334155;
    margin-bottom: 14px;
  }
  .ws-docs-cols {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 16px;
  }
  .ws-docs-box {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 13px 15px;
  }
  .ws-docs-box h4 {
    margin: 0 0 8px;
    font-size: 13.2px;
    font-weight: 700;
    color: #0f172a;
  }
  .ws-docs-box ol, .ws-docs-box ul {
    margin: 0;
    padding-left: 18px;
    color: #334155;
    font-size: 13px;
    line-height: 1.65;
  }
  .ws-docs-box li + li {
    margin-top: 4px;
  }
  .ws-docs-tip {
    margin-top: 12px;
    padding: 9px 12px;
    border-radius: 6px;
    background: #fffbeb;
    border: 1px solid #fde68a;
    color: #92400e;
    font-size: 12.5px;
    line-height: 1.5;
  }
  .ws-docs-badge {
    display: inline-block;
    padding: 2px 7px;
    border-radius: 5px;
    font-size: 11.5px;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
  }
  .ws-docs-badge-ok { background: #dcfce7; color: #166534; }
  .ws-docs-badge-info { background: #e0f2fe; color: #075985; }
  .ws-docs-badge-warn { background: #fef3c7; color: #92400e; }
  .ws-docs-az-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
    gap: 12px;
  }
  .ws-docs-az-card {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 12px 14px;
  }
  .ws-docs-az-letter {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    border-radius: 6px;
    background: #0f172a;
    color: #ffffff;
    font-weight: 700;
    font-size: 12px;
    margin-right: 7px;
  }
  .ws-docs-empty {
    display: none;
    text-align: center;
    padding: 28px 18px;
    background: #ffffff;
    border: 1px dashed #cbd5e1;
    border-radius: 10px;
    color: #64748b;
    margin-bottom: 18px;
  }
  @media (max-width: 980px) {
    .ws-docs-layout {
      grid-template-columns: 1fr;
    }
    .ws-docs-toc {
      position: static;
      max-height: none;
    }
  }
</style>
"""


DOCS_JS = """
<script>
  (function() {
    var activeCat = 'all';
    var searchInput = document.getElementById('wsDocsSearchInput');
    var clearBtn = document.getElementById('wsDocsSearchClear');
    var statusLabel = document.getElementById('wsDocsFilterStatus');
    var emptyNotice = document.getElementById('wsDocsEmptyNotice');
    var filterBtns = document.querySelectorAll('.ws-docs-filter-btn');
    var chapterEls = document.querySelectorAll('.ws-docs-chapter');
    var mapRows = document.querySelectorAll('.ws-docs-map-row');
    var azCards = document.querySelectorAll('.ws-docs-az-card');

    function applyFilters() {
      var q = (searchInput && searchInput.value ? searchInput.value : '').trim().toLowerCase();
      var visibleChapters = 0;
      var visibleRows = 0;

      chapterEls.forEach(function(el) {
        var cat = el.getAttribute('data-cat') || '';
        var text = (el.textContent || '').toLowerCase();
        var catOk = (activeCat === 'all' || cat === activeCat);
        var qOk = (!q || text.indexOf(q) !== -1);
        var show = catOk && qOk;
        el.style.display = show ? '' : 'none';
        if (show) visibleChapters += 1;
      });

      mapRows.forEach(function(row) {
        var cat = row.getAttribute('data-cat') || '';
        var text = (row.textContent || '').toLowerCase();
        var catOk = (activeCat === 'all' || cat === activeCat);
        var qOk = (!q || text.indexOf(q) !== -1);
        var show = catOk && qOk;
        row.style.display = show ? '' : 'none';
        if (show) visibleRows += 1;
      });

      azCards.forEach(function(card) {
        var cat = card.getAttribute('data-cat') || '';
        var text = (card.textContent || '').toLowerCase();
        var catOk = (activeCat === 'all' || cat === activeCat);
        var qOk = (!q || text.indexOf(q) !== -1);
        card.style.display = (catOk && qOk) ? '' : 'none';
      });

      if (statusLabel) {
        statusLabel.textContent = 'Showing ' + visibleChapters + ' manual chapter(s) and ' + visibleRows + ' feature location(s)';
      }
      if (emptyNotice) {
        emptyNotice.style.display = (visibleChapters === 0 && visibleRows === 0) ? 'block' : 'none';
      }
    }

    filterBtns.forEach(function(btn) {
      btn.addEventListener('click', function() {
        activeCat = btn.getAttribute('data-filter') || 'all';
        filterBtns.forEach(function(b) { b.classList.remove('is-active'); });
        btn.classList.add('is-active');
        applyFilters();
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', applyFilters);
    }
    if (clearBtn) {
      clearBtn.addEventListener('click', function() {
        if (searchInput) searchInput.value = '';
        activeCat = 'all';
        filterBtns.forEach(function(b) {
          b.classList.toggle('is-active', b.getAttribute('data-filter') === 'all');
        });
        applyFilters();
      });
    }
    applyFilters();
  })();
</script>
"""


def _safe_int_var(sql: str, params: tuple[Any, ...] = ()) -> int:
    try:
        return int(wsdb.get_var(sql, params) or 0)
    except Exception:
        return 0


def _collect_platform_snapshot(user: dict[str, Any]) -> dict[str, Any]:
    p = ws_config.WS_TABLE_PREFIX
    site_title = str(get_option("blogname", "Workshop") or "Workshop")
    site_url = str(get_option("siteurl", "http://localhost:3000") or "http://localhost:3000")
    active_theme = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME) or ws_config.WS_DEFAULT_THEME)

    posts_pub = _safe_int_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='post' AND post_status='publish'")
    posts_draft = _safe_int_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='post' AND post_status='draft'")
    pages_pub = _safe_int_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='page' AND post_status='publish'")
    media_cnt = _safe_int_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='attachment'")
    comments_cnt = _safe_int_var(f"SELECT COUNT(*) FROM {p}comments")
    comments_pending = _safe_int_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved='0'")
    users_cnt = _safe_int_var(f"SELECT COUNT(*) FROM {p}users")
    links_cnt = _safe_int_var(f"SELECT COUNT(*) FROM {p}links")
    cat_cnt = _safe_int_var(f"SELECT COUNT(*) FROM {p}term_taxonomy WHERE taxonomy='category'")
    tag_cnt = _safe_int_var(f"SELECT COUNT(*) FROM {p}term_taxonomy WHERE taxonomy='post_tag'")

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
        db_stats = {
            "engine": ws_config.WS_DB_ENGINE,
            "server_version": ws_config.WS_DB_ENGINE,
            "storage_size": "-",
            "table_count": 0,
            "total_rows": 0,
        }
    try:
        parity = audit_wordpress_parity()
    except Exception:
        parity = {"parity_percent": 100.0, "matched_tables": 12, "total_tables": 12, "engine_label": ws_config.WS_DB_ENGINE}

    ready_drivers = [meta["label"] for key, meta in SUPPORTED_DATABASES.items() if is_driver_available(key)]

    sec_cfg = get_option("ws_security_settings", {})
    if not isinstance(sec_cfg, dict):
        sec_cfg = {}
    threat_logs = get_option("ws_security_threat_logs", [])
    threat_cnt = len(threat_logs) if isinstance(threat_logs, list) else 0

    try:
        cron_events = ws_get_scheduled_events()
    except Exception:
        cron_events = []

    detected_runtimes = []
    for label, cmd in (
        ("Python", "python3"),
        ("Node.js", "node"),
        ("PHP", "php"),
        ("GCC", "gcc"),
        ("Go", "go"),
        ("Rust", "rustc"),
        ("Ruby", "ruby"),
        ("Perl", "perl"),
        ("Bun", "bun"),
    ):
        if shutil.which(cmd):
            detected_runtimes.append(label)

    base_dir = ws_config.BASE_DIR
    has_tunnel = (base_dir / "Tunnel" / "tunnel_manager.py").is_file()
    desktop_packages = []
    if (base_dir / "Desktop" / "windows").is_dir():
        desktop_packages.append("Windows .exe")
    if (base_dir / "Desktop" / "macos").is_dir():
        desktop_packages.append("macOS .dmg")
    if (base_dir / "Desktop" / "linux").is_dir():
        desktop_packages.append("Linux .deb / .AppImage")

    return {
        "site_title": site_title,
        "site_url": site_url,
        "version": ws_config.WS_VERSION,
        "wp_compat": ws_config.WS_COMPAT_WP_VERSION,
        "python_ver": platform.python_version(),
        "os_label": f"{platform.system()} {platform.machine()}",
        "user_name": str(user.get("display_name") or user.get("user_login") or "Admin"),
        "user_role": str(user.get("role") or "administrator"),
        "active_theme": active_theme,
        "posts_pub": posts_pub,
        "posts_draft": posts_draft,
        "pages_pub": pages_pub,
        "media_cnt": media_cnt,
        "comments_cnt": comments_cnt,
        "comments_pending": comments_pending,
        "users_cnt": users_cnt,
        "links_cnt": links_cnt,
        "cat_cnt": cat_cnt,
        "tag_cnt": tag_cnt,
        "themes": themes,
        "plugins": plugins,
        "active_plugins": sum(1 for pl in plugins if pl.get("active")),
        "fonts_cnt": len(fonts),
        "hooks_actions": len(registry.actions),
        "hooks_filters": len(registry.filters),
        "shortcodes_cnt": len(registry.shortcodes),
        "mounted_apps": mounted_apps,
        "active_apps": sum(1 for a in mounted_apps if a.get("status") == "active"),
        "blueprints_cnt": len(ENTERPRISE_BLUEPRINTS),
        "collections": collections,
        "api_keys_cnt": len(api_keys),
        "webhooks_cnt": len(webhooks),
        "pub_mode": str(pub_settings.get("serving_mode") or "hybrid"),
        "pub_projects_cnt": len(pub_projects),
        "pub_domains_cnt": len(pub_settings.get("domain_bindings") or []),
        "services_cnt": len(managed_services),
        "running_services_cnt": sum(1 for s in managed_services if s.get("running")),
        "db_stats": db_stats,
        "parity": parity,
        "ready_drivers": ready_drivers,
        "waf_enabled": bool(sec_cfg.get("waf_enabled", True)),
        "waf_mode": str(sec_cfg.get("firewall_mode") or "paranoid"),
        "threat_cnt": threat_cnt,
        "cron_cnt": len(cron_events),
        "detected_runtimes": detected_runtimes,
        "has_tunnel": has_tunnel,
        "desktop_packages": desktop_packages,
    }


def _build_feature_locator_rows(snap: dict[str, Any]) -> list[tuple[str, str, str, str, str, str, str]]:
    """
    Return rows as:
    (category_key, feature_name, sidebar_path, description, live_status, badge_class, href)
    """
    db = snap["db_stats"]
    par = snap["parity"]
    waf_lbl = f"Active ({snap['waf_mode']})" if snap["waf_enabled"] else "Paused"
    waf_cls = "ws-docs-badge-ok" if snap["waf_enabled"] else "ws-docs-badge-warn"
    rt_text = ", ".join(snap["detected_runtimes"][:4]) or "Python Built-in"
    if len(snap["detected_runtimes"]) > 4:
        rt_text += f" +{len(snap['detected_runtimes']) - 4} more"

    return [
        ("getting-started", "Dashboard Home & Quick Draft", "Dashboard → Home", "Site KPI summary, compatibility counts, recent content, and Quick Draft composer.", f"{snap['posts_pub']} posts · {snap['pages_pub']} pages", "ws-docs-badge-info", "/ws-admin/"),
        ("getting-started", "About Workshop & Credits", "Dashboard → About Workshop", "Founder credits (Delowar Hossen), suite architecture overview, and use cases.", f"v{snap['version']}", "ws-docs-badge-info", "/ws-admin/about"),
        ("getting-started", "Docs & A–Z User Manual", "Dashboard → Docs", "Live platform telemetry, feature locator, and complete A–Z user manual.", "Live & Dynamic", "ws-docs-badge-ok", "/ws-admin/docs"),
        ("getting-started", "Site Health Diagnostics", "Dashboard → Site Health", "Inspects Python runtime, database health, extensions, security checks, and cache.", f"Python {snap['python_ver']}", "ws-docs-badge-ok", "/ws-admin/site-health"),
        ("publishing", "Posts Manager", "Posts → All Posts", "Create, filter, Quick Edit, trash, and restore blog articles with Gutenberg blocks.", f"{snap['posts_pub']} live · {snap['posts_draft']} draft", "ws-docs-badge-info", "/ws-admin/edit"),
        ("publishing", "Block & Post Editor", "Posts → Add New Post", "Rich editor with Gutenberg blocks, slug control, featured image, and revision history.", "Block + Classic", "ws-docs-badge-ok", "/ws-admin/post-new"),
        ("publishing", "Categories & Tags", "Posts → Categories / Tags", "Organize posts hierarchically by category or non-hierarchically with tags.", f"{snap['cat_cnt']} cats · {snap['tag_cnt']} tags", "ws-docs-badge-info", "/ws-admin/edit-tags?taxonomy=category"),
        ("publishing", "Media Library", "Media → Library", "Upload images, PDFs, audio, and files; inspect URLs and attach featured images.", f"{snap['media_cnt']} files", "ws-docs-badge-info", "/ws-admin/upload"),
        ("publishing", "Pages Manager", "Pages → All Pages", "Build static landing pages, About/Contact pages, and assign custom front pages.", f"{snap['pages_pub']} published", "ws-docs-badge-info", "/ws-admin/edit?post_type=page"),
        ("publishing", "Comments & Discussion Moderation", "Comments", "Approve, hold, mark spam, trash, and moderate visitor comments on posts.", f"{snap['comments_cnt']} total · {snap['comments_pending']} pending", "ws-docs-badge-warn" if snap["comments_pending"] else "ws-docs-badge-info", "/ws-admin/edit-comments"),
        ("appearance", "Themes & One-Click Switcher", "Appearance → Themes", "Switch active site themes instantly across Python block and classic themes.", f"Active: {snap['active_theme']} ({len(snap['themes'])})", "ws-docs-badge-ok", "/ws-admin/themes"),
        ("appearance", "Install Theme from ZIP", "Appearance → Add New Theme", "Upload and extract WordPress-compatible theme .zip archives cleanly.", f"{len(snap['themes'])} installed", "ws-docs-badge-info", "/ws-admin/theme-install"),
        ("appearance", "Full Site Editor (FSE)", "Appearance → Site Editor (FSE)", "Visually edit header/footer templates, global colors, typography, and block layouts.", "Visual FSE Ready", "ws-docs-badge-ok", "/ws-admin/site-editor"),
        ("appearance", "Font Library", "Appearance → Font Library", "Manage installed webfont families and typography presets across your active theme.", f"{snap['fonts_cnt']} fonts", "ws-docs-badge-info", "/ws-admin/font-library"),
        ("appearance", "Live Customizer & Header/BG", "Appearance → Customize", "Configure site title, tagline, custom header banners, and background styling.", "Live Sync", "ws-docs-badge-info", "/ws-admin/customize"),
        ("appearance", "Navigation Menus & Widgets", "Appearance → Menus / Widgets", "Manage primary navbar links, search/recent-post widgets, and custom HTML widgets.", "Active", "ws-docs-badge-info", "/ws-admin/nav-menus"),
        ("appearance", "Theme File Editor", "Appearance → Theme File Editor", "Edit active theme templates, CSS, and theme.json safely from the browser.", "Code Editor", "ws-docs-badge-info", "/ws-admin/theme-editor"),
        ("plugins", "Installed Plugins & Bridge", "Plugins → Installed Plugins", "Activate/deactivate native Python plugins and PHP WordPress-bridge plugins.", f"{snap['active_plugins']} / {len(snap['plugins'])} active", "ws-docs-badge-ok", "/ws-admin/plugins"),
        ("plugins", "Add New Plugin & File Editor", "Plugins → Add New Plugin", "Upload plugin .zip packages or inspect and customize plugin source files.", f"{snap['hooks_actions']} actions · {snap['shortcodes_cnt']} shortcodes", "ws-docs-badge-info", "/ws-admin/plugin-install"),
        ("studio", "App Runtime (Laravel / Python / SPA)", "Studio → App Runtime", "1-click Enterprise Blueprints, Laravel MVC / Python app scaffold, .zip deploy & .env.", f"{snap['active_apps']} active / {len(snap['mounted_apps'])} mounted", "ws-docs-badge-ok", "/ws-admin/app-studio"),
        ("studio", "Backend Data Models (BaaS)", "Studio → Backend Data Models", "Define custom JSON/relational collections exposed instantly at /ws-json/app/v1/*.", f"{len(snap['collections'])} collections", "ws-docs-badge-info", "/ws-admin/baas-models"),
        ("studio", "Desktop & OS Builder", "Studio → Desktop & OS Builder", "Export cross-platform desktop/mobile bundles wired to your live CMS & BaaS APIs.", f"{len(snap['desktop_packages'])} host builds ready", "ws-docs-badge-ok", "/ws-admin/app-builder"),
        ("studio", "API Keys & Event Webhooks", "Studio → API Keys & Webhooks", "Issue bearer API keys for apps/clients and dispatch HTTP webhooks on data events.", f"{snap['api_keys_cnt']} keys · {snap['webhooks_cnt']} hooks", "ws-docs-badge-info", "/ws-admin/api-keys"),
        ("public-html", "cPanel public_html File Manager", "Public html → File Manager", "Browse folders, create HTML/PHP/JS files, upload/extract ZIPs, edit code, and chmod.", f"{snap['pub_projects_cnt']} project folders", "ws-docs-badge-ok", "/ws-admin/public-html"),
        ("public-html", "cPanel & Domain Settings", "Public html → cPanel & Domain Settings", "Switch serving mode (hybrid, primary_root, project_root) and bind custom domains.", f"Mode: {snap['pub_mode']} · {snap['pub_domains_cnt']} domains", "ws-docs-badge-info", "/ws-admin/public-html?tab=settings"),
        ("public-html", "Universal Polyglot Runtime & Services", "Public html → Backend & Runtimes", "Run Python, Node, TS/Bun, PHP/Laravel, C/C++, Go, Rust, Ruby, Perl & managed daemons.", f"{rt_text} · {snap['running_services_cnt']} running", "ws-docs-badge-ok", "/ws-admin/public-html?tab=runtime"),
        ("database", "Database Manager & SQL Console", "Tools → Database Manager", "Browse tables/rows, build schemas, audit 12-table WP parity, run SQL & export .sql.", f"{db['engine'].upper()} · {db['table_count']} tables · {par['parity_percent']}%", "ws-docs-badge-ok", "/ws-admin/database"),
        ("database", "Database Engine & Setup Config", "Settings → Database & Setup", "Connect SQLite, MySQL, MariaDB, PostgreSQL, MSSQL, or Oracle and test live drivers.", f"{len(snap['ready_drivers'])}/6 drivers ready", "ws-docs-badge-ok", "/ws-admin/setup-config"),
        ("security-api", "Enterprise Security Shield (WAF)", "Settings → Security", "Configure SQLi/XSS/Traversal firewall rules, security mode, and threat audit logs.", f"{waf_lbl} · {snap['threat_cnt']} logs", waf_cls, "/ws-admin/security"),
        ("security-api", "Users, Roles & Application Passwords", "Users → All Users / Profile", "Manage user roles, admin color schemes, and generate REST Application Passwords.", f"{snap['users_cnt']} users · {snap['user_role']}", "ws-docs-badge-info", "/ws-admin/users"),
        ("security-api", "Import / Export (WXR XML)", "Tools → Import / Export", "Migrate posts, pages, authors, categories, and tags via WordPress WXR XML files.", "WXR 1.2 Compatible", "ws-docs-badge-info", "/ws-admin/export"),
        ("security-api", "Scheduled Cron & Links Manager", "Tools → Scheduled Cron / Links", "Inspect or trigger background scheduled hooks and curate blogroll/external links.", f"{snap['cron_cnt']} jobs · {snap['links_cnt']} links", "ws-docs-badge-info", "/ws-admin/cron"),
        ("security-api", "Privacy & GDPR Compliance Tools", "Tools → Export / Erase Personal Data", "Process user personal data export and erasure requests plus privacy policy guides.", "GDPR Compliant", "ws-docs-badge-info", "/ws-admin/export-personal-data"),
        ("security-api", "General, Permalinks & Connectors", "Settings → General / Permalinks", "Configure site URL, timezone, reading/writing, pretty permalinks, and connectors.", "All Settings Active", "ws-docs-badge-info", "/ws-admin/options-general"),
    ]


def _build_chapters(snap: dict[str, Any]) -> list[dict[str, Any]]:
    db = snap["db_stats"]
    par = snap["parity"]
    apps_names = ", ".join(a["name"] for a in snap["mounted_apps"][:3]) or "None deployed yet"
    col_names = ", ".join(c["slug"] for c in snap["collections"][:4]) or "None created yet"
    theme_names = ", ".join(t["slug"] for t in snap["themes"][:4]) or snap["active_theme"]
    plugin_names = ", ".join(pl["name"] for pl in snap["plugins"][:4]) or "Core bridge ready"
    ready_drv = ", ".join(snap["ready_drivers"]) or "SQLite"
    runtimes_str = ", ".join(snap["detected_runtimes"]) or "Python 3"

    return [
        {
            "id": "ch-01",
            "num": "Chapter 01",
            "cat": "getting-started",
            "cat_label": "Getting Started",
            "title": "Dashboard, Sidebar Navigation & Admin Workspace",
            "cta_label": "Open Dashboard",
            "cta_href": "/ws-admin/",
            "live_note": (
                f"Logged in as <strong>{esc_html(snap['user_name'])}</strong> "
                f"(role: <code class='mono'>{esc_html(snap['user_role'])}</code>) on "
                f"<strong>{esc_html(snap['site_title'])}</strong> · Workshop <code class='mono'>v{esc_html(snap['version'])}</code>."
            ),
            "steps": [
                "Use the sticky topbar to jump to your live frontend (<strong>Visit Site ↗</strong>), start an article (<strong>+ New Post</strong>), launch the <strong>Site Editor</strong>, or edit your profile.",
                "Navigate modules using the left sidebar. The sidebar scrolls independently when minimized or expanded so every menu item remains reachable at any screen height.",
                "Click <strong>Minimize Menu</strong> at the bottom of the sidebar to switch to compact icon-only mode; hover any icon to reveal a floating flyout submenu.",
                "Use the <strong>Quick Draft</strong> widget on Dashboard → Home to jot down post ideas immediately without opening the full editor.",
                "Check <strong>Dashboard → Site Health</strong> for Python environment details, database diagnostics, and extension readiness.",
            ],
            "locations": [
                "<strong>Dashboard Home:</strong> <a href='/ws-admin/'>Dashboard → Home</a>",
                "<strong>About &amp; Founder:</strong> <a href='/ws-admin/about'>Dashboard → About Workshop</a>",
                "<strong>Platform Docs:</strong> <a href='/ws-admin/docs'>Dashboard → Docs</a>",
                "<strong>Site Health:</strong> <a href='/ws-admin/site-health'>Dashboard → Site Health</a>",
                "<strong>Color Schemes:</strong> <a href='/ws-admin/profile'>Users → Profile</a>",
            ],
            "tip": "Your collapsed/expanded sidebar preference and chosen Admin Color Scheme are remembered automatically across sessions.",
        },
        {
            "id": "ch-02",
            "num": "Chapter 02",
            "cat": "publishing",
            "cat_label": "Publishing & Media",
            "title": "Editorial Publishing: Posts, Pages, Gutenberg Blocks & Revisions",
            "cta_label": "Write New Post",
            "cta_href": "/ws-admin/post-new",
            "live_note": (
                f"Live content inventory: <strong>{snap['posts_pub']}</strong> published posts, "
                f"<strong>{snap['posts_draft']}</strong> drafts, <strong>{snap['pages_pub']}</strong> pages, "
                f"<strong>{snap['cat_cnt']}</strong> categories, and <strong>{snap['tag_cnt']}</strong> tags."
            ),
            "steps": [
                "Open <strong>Posts → Add New Post</strong> (or <strong>Pages → Add New Page</strong>) to launch the block-compatible content editor.",
                "Add headings, paragraphs, images, code blocks, or HTML; customize the URL slug (<em>post_name</em>), excerpt, publish status (Publish / Draft / Private), and comment toggle.",
                "Assign Categories or Tags in the right-hand inspector and attach a Featured Image from your Media Library.",
                "Every update saves an automatic snapshot—click <strong>View Revisions</strong> inside any post editor to compare or restore previous versions in one click.",
                "Use <strong>Quick Edit</strong> on the All Posts / All Pages table to rename titles, slugs, and publish statuses without leaving the list.",
            ],
            "locations": [
                "<strong>All Posts / Pages:</strong> <a href='/ws-admin/edit'>Posts → All Posts</a> · <a href='/ws-admin/edit?post_type=page'>Pages → All Pages</a>",
                "<strong>Categories &amp; Tags:</strong> <a href='/ws-admin/edit-tags?taxonomy=category'>Posts → Categories</a> · <a href='/ws-admin/edit-tags?taxonomy=post_tag'>Posts → Tags</a>",
                "<strong>WXR Migration:</strong> <a href='/ws-admin/import'>Tools → Import (WXR)</a> · <a href='/ws-admin/export'>Tools → Export (WXR)</a>",
            ],
            "tip": "Migrating from WordPress? Export a standard WXR XML file from WordPress and import all posts, pages, and taxonomies cleanly via Tools → Import (WXR).",
        },
        {
            "id": "ch-03",
            "num": "Chapter 03",
            "cat": "publishing",
            "cat_label": "Publishing & Media",
            "title": "Media Library & Asset Uploads",
            "cta_label": "Open Media Library",
            "cta_href": "/ws-admin/upload",
            "live_note": (
                f"Your Media Library currently stores <strong>{snap['media_cnt']}</strong> uploaded media asset(s) inside <code class='mono'>ws-content/uploads/</code>."
            ),
            "steps": [
                "Go to <strong>Media → Library</strong> and select images, documents, audio, or video files to upload directly to your server.",
                "Copy any uploaded file's direct <code class='mono'>/ws-content/uploads/...</code> URL to embed inside posts, pages, Studio apps, or custom HTML.",
                "Configure default thumbnail, medium, and large crop sizes under <strong>Settings → Media</strong>.",
                "Select any uploaded image as a Post or Page <strong>Featured Image</strong> directly from the editor.",
            ],
            "locations": [
                "<strong>Media Library:</strong> <a href='/ws-admin/upload'>Media → Library</a>",
                "<strong>Media Settings:</strong> <a href='/ws-admin/options-media'>Settings → Media</a>",
            ],
            "tip": "Executable or dangerous extensions are automatically sanitized on upload to keep public media folders secure.",
        },
        {
            "id": "ch-04",
            "num": "Chapter 04",
            "cat": "publishing",
            "cat_label": "Publishing & Media",
            "title": "Comments Moderation & Discussion Rules",
            "cta_label": "Moderate Comments",
            "cta_href": "/ws-admin/edit-comments",
            "live_note": (
                f"Total comments: <strong>{snap['comments_cnt']}</strong> "
                f"(<strong>{snap['comments_pending']}</strong> awaiting moderation)."
            ),
            "steps": [
                "Visit <strong>Comments</strong> in the sidebar to filter comments by All, Pending, Approved, Spam, or Trash.",
                "Use single-click row actions to Approve, Unapprove, Mark as Spam, or Trash comments.",
                "Customize whether visitors must register before commenting or require manual approval in <strong>Settings → Discussion</strong>.",
            ],
            "locations": [
                "<strong>Comment Queue:</strong> <a href='/ws-admin/edit-comments'>Comments</a>",
                "<strong>Discussion Settings:</strong> <a href='/ws-admin/options-discussion'>Settings → Discussion</a>",
            ],
            "tip": "You can disable comments per-article inside Quick Edit or globally for new posts from Settings → Discussion.",
        },
        {
            "id": "ch-05",
            "num": "Chapter 05",
            "cat": "appearance",
            "cat_label": "Appearance & FSE",
            "title": "Themes, Full Site Editor (FSE), Fonts, Menus & Widgets",
            "cta_label": "Open Site Editor",
            "cta_href": "/ws-admin/site-editor",
            "live_note": (
                f"Active theme: <code class='mono'>{esc_html(snap['active_theme'])}</code> · "
                f"<strong>{len(snap['themes'])}</strong> theme(s) installed (<span class='mono'>{esc_html(theme_names)}</span>) · "
                f"<strong>{snap['fonts_cnt']}</strong> font(s) available."
            ),
            "steps": [
                "Switch themes anytime at <strong>Appearance → Themes</strong>, or upload a custom/WordPress theme package via <strong>Appearance → Add New Theme</strong> (.zip).",
                "Launch <strong>Appearance → Site Editor (FSE)</strong> to visually configure your site header, footer, layout container, and block theme tokens.",
                "Use <strong>Appearance → Customize</strong> and <strong>Header &amp; Background</strong> to adjust site title, tagline, colors, and hero visuals.",
                "Manage navigation bar links under <strong>Appearance → Menus</strong> and toggle Search, Recent Posts, Categories, or Custom HTML blocks under <strong>Appearance → Widgets</strong>.",
                "Edit theme CSS, HTML templates, or <code class='mono'>theme.json</code> directly using <strong>Appearance → Theme File Editor</strong>.",
            ],
            "locations": [
                "<strong>Themes &amp; Upload:</strong> <a href='/ws-admin/themes'>Appearance → Themes</a> · <a href='/ws-admin/theme-install'>Add New Theme</a>",
                "<strong>Visual FSE &amp; Fonts:</strong> <a href='/ws-admin/site-editor'>Site Editor (FSE)</a> · <a href='/ws-admin/font-library'>Font Library</a>",
                "<strong>Menus, Widgets &amp; Code:</strong> <a href='/ws-admin/nav-menus'>Menus</a> · <a href='/ws-admin/widgets'>Widgets</a> · <a href='/ws-admin/theme-editor'>Theme File Editor</a>",
            ],
            "tip": "Both native Python block themes and standard WordPress PHP/block theme archives are supported seamlessly.",
        },
        {
            "id": "ch-06",
            "num": "Chapter 06",
            "cat": "plugins",
            "cat_label": "Plugins & Bridge",
            "title": "Plugins, WordPress PHP Compatibility Bridge & Hook System",
            "cta_label": "Manage Plugins",
            "cta_href": "/ws-admin/plugins",
            "live_note": (
                f"Plugins: <strong>{snap['active_plugins']}</strong> active of <strong>{len(snap['plugins'])}</strong> installed "
                f"(<span class='mono'>{esc_html(plugin_names)}</span>) · "
                f"<strong>{snap['hooks_actions']}</strong> actions, <strong>{snap['hooks_filters']}</strong> filters, "
                f"and <strong>{snap['shortcodes_cnt']}</strong> shortcodes registered."
            ),
            "steps": [
                "Open <strong>Plugins → Installed Plugins</strong> to Activate, Deactivate, or cleanly Delete installed extensions.",
                "Install new plugins by uploading a <code class='mono'>.zip</code> package in <strong>Plugins → Add New Plugin</strong> or placing Python modules inside <code class='mono'>ws-content/plugins/</code>.",
                "Plugins can register custom sidebar pages (via <code class='mono'>admin_menu</code> hooks), frontend shortcodes, and filter hooks.",
                "Use <strong>Plugins → Plugin File Editor</strong> to inspect or tweak plugin code right from your browser.",
            ],
            "locations": [
                "<strong>Plugins List:</strong> <a href='/ws-admin/plugins'>Plugins → Installed Plugins</a>",
                "<strong>Upload Plugin ZIP:</strong> <a href='/ws-admin/plugin-install'>Plugins → Add New Plugin</a>",
                "<strong>Plugin Code Editor:</strong> <a href='/ws-admin/plugin-editor'>Plugins → Plugin File Editor</a>",
            ],
            "tip": "Workshop includes a PHP compatibility bridge that parses common WordPress plugin headers, hooks, and shortcodes automatically.",
        },
        {
            "id": "ch-07",
            "num": "Chapter 07",
            "cat": "studio",
            "cat_label": "Studio, BaaS & OS",
            "title": "Studio: App Runtime (Laravel / Python / SPA), BaaS Data Models & Webhooks",
            "cta_label": "Open App Studio",
            "cta_href": "/ws-admin/app-studio",
            "live_note": (
                f"Mounted apps: <strong>{len(snap['mounted_apps'])}</strong> ({esc_html(apps_names)}) · "
                f"BaaS collections: <strong>{len(snap['collections'])}</strong> ({esc_html(col_names)}) · "
                f"<strong>{snap['api_keys_cnt']}</strong> API key(s) &amp; <strong>{snap['webhooks_cnt']}</strong> webhook(s)."
            ),
            "steps": [
                "Open <strong>Studio → App Runtime</strong> to launch a <strong>1-Click Enterprise Blueprint</strong> (SaaS CRM, Inventory, Booking, etc.) or scaffold a custom Laravel MVC / Python / Node SPA portal mounted at <code class='mono'>/apps/&lt;slug&gt;/</code>.",
                "Upload full application <code class='mono'>.zip</code> bundles and edit per-app secrets via the built-in <strong>.env</strong> editor.",
                "Go to <strong>Studio → Backend Data Models</strong> to create dynamic BaaS collections with typed fields; Workshop automatically exposes CRUD REST endpoints at <code class='mono'>/ws-json/app/v1/&lt;collection&gt;</code>.",
                "Create bearer API keys and register outbound HTTP event webhooks under <strong>Studio → API Keys &amp; Webhooks</strong>.",
            ],
            "locations": [
                "<strong>App Runtime:</strong> <a href='/ws-admin/app-studio'>Studio → App Runtime (Laravel / Py)</a>",
                "<strong>BaaS Data Models:</strong> <a href='/ws-admin/baas-models'>Studio → Backend Data Models</a>",
                "<strong>API Keys &amp; Webhooks:</strong> <a href='/ws-admin/api-keys'>Studio → API Keys &amp; Webhooks</a>",
            ],
            "tip": "Any BaaS collection marked Public Read can power Jamstack frontends, mobile apps, or public dashboards immediately without boilerplate backend code.",
        },
        {
            "id": "ch-08",
            "num": "Chapter 08",
            "cat": "studio",
            "cat_label": "Studio, BaaS & OS",
            "title": "Desktop & OS Builder + Standalone Windows / macOS / Linux Installers",
            "cta_label": "Open OS Builder",
            "cta_href": "/ws-admin/app-builder",
            "live_note": (
                f"Desktop builder active · Host installer blueprints detected: "
                f"<strong>{esc_html(', '.join(snap['desktop_packages']) or 'Ready')}</strong>."
            ),
            "steps": [
                "Navigate to <strong>Studio → Desktop &amp; OS Builder</strong> to package any mounted Studio app or BaaS collection into a target OS project bundle.",
                "Enter your App Name, Bundle ID (e.g., <code class='mono'>com.company.portal</code>), Brand Accent Color, Backend URL, and Target OS (Windows, macOS, Linux, Android, iOS), then click Build &amp; Download.",
                "For running Workshop CMS itself as a standalone desktop server app without manually installing Python or DB drivers, use the native installers inside the repository's <code class='mono'>Desktop/</code> directory (Windows <code class='mono'>.exe</code> with pre-bundled DB drivers, macOS <code class='mono'>.dmg</code>, Linux <code class='mono'>.deb</code> &amp; <code class='mono'>.AppImage</code>).",
            ],
            "locations": [
                "<strong>OS &amp; App Builder:</strong> <a href='/ws-admin/app-builder'>Studio → Desktop &amp; OS Builder</a>",
                "<strong>Native Desktop Folder:</strong> <code class='mono'>Desktop/windows/</code> · <code class='mono'>Desktop/macos/</code> · <code class='mono'>Desktop/linux/</code>",
            ],
            "tip": "The Windows installer bundles Python 3.12 + PyMySQL + Psycopg2/pg8000 + PyMSSQL + Oracledb automatically so all 6 database engines work out of the box.",
        },
        {
            "id": "ch-09",
            "num": "Chapter 09",
            "cat": "public-html",
            "cat_label": "Public html & Runtimes",
            "title": "Public html: cPanel File Manager, Domain Routing & Polyglot Backend Runtimes",
            "cta_label": "Open File Manager",
            "cta_href": "/ws-admin/public-html",
            "live_note": (
                f"Serving mode: <code class='mono'>{esc_html(snap['pub_mode'])}</code> · "
                f"<strong>{snap['pub_projects_cnt']}</strong> project folder(s) · "
                f"<strong>{snap['pub_domains_cnt']}</strong> domain binding(s) · "
                f"Detected host compilers/runtimes: <span class='mono'>{esc_html(runtimes_str)}</span>."
            ),
            "steps": [
                "Open <strong>Public html → File Manager</strong> to browse directories, create starter HTML5/PHP/Python files, edit code inline, upload &amp; extract <code class='mono'>.zip</code> packages, or update <code class='mono'>chmod</code> permissions.",
                "Go to <strong>Public html → cPanel &amp; Domain Settings</strong> to choose your serving mode: <strong>Hybrid</strong> (<code class='mono'>/public_html/...</code> alongside CMS), <strong>Primary Root</strong> (serves <code class='mono'>public_html</code> at <code class='mono'>/</code>), or <strong>Project Root</strong>, plus bind custom domains/subdomains.",
                "Open <strong>Public html → Backend &amp; Runtimes</strong> to enable execution across Python (WSGI/Flask/CGI), Node.js, TypeScript/Bun, PHP/Laravel, C/C++ (auto-compiled via GCC/G++), Go, Rust, Ruby, and Perl.",
                "Configure per-project <code class='mono'>.env</code> variables, provision project-local SQLite databases, install dependencies, and start/stop persistent background servers via the Managed App Process Supervisor &amp; Reverse Proxy.",
            ],
            "locations": [
                "<strong>cPanel File Manager:</strong> <a href='/ws-admin/public-html'>Public html → File Manager</a>",
                "<strong>Domain &amp; Hosting Mode:</strong> <a href='/ws-admin/public-html?tab=settings'>Public html → cPanel &amp; Domain Settings</a>",
                "<strong>Polyglot Runtimes &amp; Proxy:</strong> <a href='/ws-admin/public-html?tab=runtime'>Public html → Backend &amp; Runtimes</a>",
            ],
            "tip": "Sensitive files (.env, .db, sqlite3, private runtime folders) inside public_html are blocked from raw public download automatically by Workshop's security layer.",
        },
        {
            "id": "ch-10",
            "num": "Chapter 10",
            "cat": "database",
            "cat_label": "Database Engine",
            "title": "Database Manager, SQL Console & 6-Engine Switching",
            "cta_label": "Open Database Manager",
            "cta_href": "/ws-admin/database",
            "live_note": (
                f"Active engine: <strong>{esc_html(par.get('engine_label', db['engine']))}</strong> "
                f"(<code class='mono'>{esc_html(db['server_version'])}</code> · {esc_html(db['storage_size'])}) · "
                f"<strong>{db['table_count']}</strong> tables · "
                f"WordPress 12-Table Parity: <strong>{par['parity_percent']}%</strong> · "
                f"Ready drivers: <span class='mono'>{esc_html(ready_drv)}</span>."
            ),
            "steps": [
                "Open <strong>Tools → Database Manager</strong> for a full overview of database tables, row counts, storage size, and WordPress 12-table core parity verification.",
                "Browse and search live table rows, inspect indexes/columns, edit or insert rows visually, and create new custom tables or columns without writing raw DDL.",
                "Run multi-statement queries inside the interactive <strong>SQL Console</strong> (complete with saved query history), or export/import cross-dialect <code class='mono'>.sql</code> dumps.",
                "Go to <strong>Settings → Database &amp; Setup</strong> anytime to test credentials and switch cleanly between <strong>SQLite</strong>, <strong>MySQL</strong>, <strong>MariaDB</strong>, <strong>PostgreSQL</strong>, <strong>Microsoft SQL Server</strong>, and <strong>Oracle Database</strong>.",
                "Use <strong>Saved Connection Profiles</strong> in Database Manager to bookmark staging/production servers and switch safely after a live connection check.",
            ],
            "locations": [
                "<strong>Database Manager:</strong> <a href='/ws-admin/database'>Tools → Database Manager</a>",
                "<strong>SQL Console:</strong> <a href='/ws-admin/database?tab=sql'>Tools → Database Manager → SQL Console</a>",
                "<strong>6-Engine Setup &amp; Switching:</strong> <a href='/ws-admin/setup-config'>Settings → Database &amp; Setup</a>",
                "<strong>Table Repair Utility:</strong> <a href='/ws-admin/maint/repair'>Database Repair</a>",
            ],
            "tip": "If an external database server temporarily disconnects or credentials change, you can test connectivity live on Settings → Database & Setup before committing ws-content/db-config.json.",
        },
        {
            "id": "ch-11",
            "num": "Chapter 11",
            "cat": "security-api",
            "cat_label": "Users, Security & API",
            "title": "Security Shield (WAF), User Roles, Application Passwords & Privacy",
            "cta_label": "Open Security Shield",
            "cta_href": "/ws-admin/security",
            "live_note": (
                f"Firewall status: <strong>{'Enabled' if snap['waf_enabled'] else 'Disabled'}</strong> "
                f"(mode: <code class='mono'>{esc_html(snap['waf_mode'])}</code>) · "
                f"Logged events: <strong>{snap['threat_cnt']}</strong> · "
                f"Registered users: <strong>{snap['users_cnt']}</strong>."
            ),
            "steps": [
                "Configure real-time Web Application Firewall (WAF) rules for SQL Injection, XSS, Traversal, and toggle global <strong>Save Login vs. Unsaved Mode</strong> under <strong>Settings → Security</strong>.",
                "Enforce cryptographically hashed strong passwords (10+ characters with uppercase, lowercase, numbers &amp; symbols) on login, installer setup, resets, and <strong>Users → Add New User</strong> — or click <strong>Generate</strong> to create one instantly.",
                "Manage personal session persistence anytime inside <strong>Users → Profile</strong> using the <strong>Login Save &amp; Unsave Session Policy</strong> card to stay signed in or unsave &amp; revoke active sessions.",
                "Generate dedicated <strong>Application Passwords</strong> inside <strong>Users → Profile</strong> to authenticate headless scripts or REST API clients without exposing your primary login password.",
                "Handle GDPR/privacy compliance using <strong>Tools → Export Personal Data</strong>, <strong>Erase Personal Data</strong>, and <strong>Settings → Privacy</strong>.",
            ],
            "locations": [
                "<strong>Security &amp; Session Policy:</strong> <a href='/ws-admin/security'>Settings → Security</a>",
                "<strong>Users, Profile &amp; Save/Unsave Controls:</strong> <a href='/ws-admin/users'>Users → All Users</a> · <a href='/ws-admin/profile'>Profile</a>",
                "<strong>Privacy Tools:</strong> <a href='/ws-admin/export-personal-data'>Export Data</a> · <a href='/ws-admin/erase-personal-data'>Erase Data</a>",
            ],
            "tip": "Always prefer Application Passwords for CLI/API automation and switch to Unsaved Strict Mode whenever managing your site from shared computers.",
        },
        {
            "id": "ch-12",
            "num": "Chapter 12",
            "cat": "security-api",
            "cat_label": "Users, Security & API",
            "title": "REST API, Cron Automation, CLI & Worldwide Wi-Fi Tunneling",
            "cta_label": "View Scheduled Cron",
            "cta_href": "/ws-admin/cron",
            "live_note": (
                f"Scheduled Cron jobs: <strong>{snap['cron_cnt']}</strong> · "
                f"Worldwide Tunnel engine: <strong>{'Ready (Tunnel/tunnel_manager.py)' if snap['has_tunnel'] else 'Available'}</strong>."
            ),
            "steps": [
                "Consume posts, pages, categories, tags, media, users, and site settings programmatically via <code class='mono'>/ws-json/ws/v2/</code> (fully aliased on <code class='mono'>/wp-json/wp/v2/</code>).",
                "Monitor or manually trigger recurring background hooks under <strong>Tools → Scheduled Cron</strong> or hit <code class='mono'>/ws-cron</code>.",
                "Control your server from the terminal using <code class='mono'>python3 manage.py runserver 0.0.0.0:3000</code>, <code class='mono'>initdb</code>, <code class='mono'>testdb</code>, or <code class='mono'>createsuperuser</code>.",
                "Publish your local computer &amp; Wi-Fi Workshop server securely to the public internet over HTTPS without router port-forwarding by running <code class='mono'>python3 Tunnel/tunnel_manager.py --provider cloudflare --port 3000</code> (or <code class='mono'>./Tunnel/publish_worldwide.sh</code> / <code class='mono'>Tunnel\\publish_worldwide.bat</code>).",
            ],
            "locations": [
                "<strong>REST API Root:</strong> <a href='/ws-json/ws/v2/' target='_blank' class='mono'>/ws-json/ws/v2/</a> · <a href='/wp-json/' target='_blank' class='mono'>/wp-json/</a>",
                "<strong>Feeds &amp; Sitemap:</strong> <a href='/feed/' target='_blank' class='mono'>/feed/</a> · <a href='/sitemap.xml' target='_blank' class='mono'>/sitemap.xml</a>",
                "<strong>Cron Manager:</strong> <a href='/ws-admin/cron'>Tools → Scheduled Cron</a>",
                "<strong>Tunnel Docs:</strong> <code class='mono'>Tunnel/README.md</code>",
            ],
            "tip": "Pair Cloudflare Named Tunnels in Tunnel/tunnel_manager.py with Public html → cPanel & Domain Settings to host multiple live custom-domain websites straight from your own machine.",
        },
    ]


def _build_az_glossary() -> list[tuple[str, str, str, str, str]]:
    """Return (letter, term, category, short_explanation, href)."""
    return [
        ("A", "App Studio & API Keys", "studio", "Deploy Laravel/Python/SPA apps and issue scoped API bearer keys.", "/ws-admin/app-studio"),
        ("B", "BaaS & Block Editor", "studio", "Create custom REST collections (/ws-json/app/v1/*) or author block posts.", "/ws-admin/baas-models"),
        ("C", "cPanel File Manager & Cron", "public-html", "Upload/extract ZIPs, edit files, chmod permissions, or run scheduled tasks.", "/ws-admin/public-html"),
        ("D", "Database Manager (6 Engines)", "database", "Manage SQLite, MySQL, MariaDB, PostgreSQL, MSSQL, and Oracle with SQL console.", "/ws-admin/database"),
        ("E", ".env Isolation & Export WXR", "public-html", "Per-app/project environment secrets and WordPress WXR XML backups.", "/ws-admin/export"),
        ("F", "Full Site Editor (FSE) & Fonts", "appearance", "Visual template, color token, and webfont customization.", "/ws-admin/site-editor"),
        ("G", "GDPR Privacy & General Settings", "security-api", "Personal data export/erasure tools and global site identity settings.", "/ws-admin/options-general"),
        ("H", "Hooks (Actions / Filters) & Hosting", "plugins", "Extensibility hook registry plus Hybrid / Primary Root / Project Root hosting.", "/ws-admin/plugins"),
        ("I", "Import (WXR) & Install ZIPs", "publishing", "Import WordPress XML archives or upload theme/plugin/app ZIP bundles.", "/ws-admin/import"),
        ("J", "JSON REST Endpoints", "security-api", "Unified /ws-json/ws/v2/, /wp-json/, and /ws-json/app/v1/ APIs.", "/ws-json/ws/v2/"),
        ("K", "Keys & Webhooks", "studio", "API authentication keys and outbound HTTP event webhook dispatchers.", "/ws-admin/api-keys"),
        ("L", "Laravel Bridge & Links Manager", "studio", "Run Laravel/Blade MVC views in Python and manage curated site links.", "/ws-admin/link-manager"),
        ("M", "Media Library & Navigation Menus", "publishing", "Asset uploads, featured images, and drag/assign navigation menus.", "/ws-admin/upload"),
        ("N", "Node.js / Native OS Installers", "studio", "Run Node/TS projects in public_html or export Windows/macOS/Linux apps.", "/ws-admin/app-builder"),
        ("O", "Oracle & OS Packaging", "database", "Thin-mode Oracle DB support and native Workshop Desktop packages.", "/ws-admin/setup-config"),
        ("P", "Polyglot Runtime & Permalinks", "public-html", "Execute Python, Node, PHP, C/C++, Go, Rust, Ruby, Perl & clean URL rules.", "/ws-admin/public-html?tab=runtime"),
        ("Q", "Quick Draft & Quick Edit", "publishing", "Instant draft capture on Dashboard and inline row editing in Posts/Pages.", "/ws-admin/"),
        ("R", "Revisions & Reverse Proxy", "publishing", "Restore post snapshots anytime or proxy background app daemons safely.", "/ws-admin/edit"),
        ("S", "Security Shield (WAF) & Site Health", "security-api", "SQLi/XSS/Traversal protection, threat audit logs, and runtime diagnostics.", "/ws-admin/security"),
        ("T", "Themes, Tags & Tunneling", "appearance", "Switch themes, organize post tags, and publish locally via Cloudflare Tunnel.", "/ws-admin/themes"),
        ("U", "Users & Role Access Control", "security-api", "Administrator, Editor, Author, Contributor, Subscriber roles + App Passwords.", "/ws-admin/users"),
        ("V", "Virtual Hosts (Custom Domains)", "public-html", "Map custom domains or subdomains directly to any public_html subfolder.", "/ws-admin/public-html?tab=settings"),
        ("W", "WAF, Widgets & Webhooks", "appearance", "Firewall rules, sidebar/footer widgets, and Studio event notifications.", "/ws-admin/widgets"),
        ("X", "XML Sitemap & XML-RPC", "security-api", "Automatic SEO sitemap (/sitemap.xml), RSS (/feed/), and XML-RPC (/ws-rpc).", "/sitemap.xml"),
        ("Y", "YAML/JSON Theme Tokens", "appearance", "FSE block themes read theme.json design palettes and typography scales.", "/ws-admin/theme-editor"),
        ("Z", "ZIP Deploy & Zero-Config SQLite", "studio", "1-click ZIP deployment for themes, plugins, apps, public_html & SQLite ready.", "/ws-admin/public-html"),
    ]


def view_docs(user: dict[str, Any], notice: str = "", error: str = "") -> str:
    snap = _collect_platform_snapshot(user)
    db = snap["db_stats"]
    par = snap["parity"]

    map_rows = _build_feature_locator_rows(snap)
    chapters = _build_chapters(snap)
    az_items = _build_az_glossary()

    toc_links_html = (
        '<li><a class="ws-docs-toc-link" href="#feature-locator">Where Every Feature Lives</a></li>'
        + "".join(
            f'<li><a class="ws-docs-toc-link" href="#{esc_attr(ch["id"])}">{esc_html(ch["num"])}: {esc_html(ch["title"].split(":")[0])}</a></li>'
            for ch in chapters
        )
        + '<li><a class="ws-docs-toc-link" href="#endpoint-directory">Live Endpoints &amp; CLI</a></li>'
        + '<li><a class="ws-docs-toc-link" href="#az-glossary">A–Z Quick Glossary</a></li>'
    )

    map_rows_html = "".join(
        f"""
        <tr class="ws-docs-map-row" data-cat="{esc_attr(cat)}">
          <td><strong>{esc_html(fname)}</strong></td>
          <td><span class="mono" style="font-size:12px;color:#0f172a;">{esc_html(spath)}</span></td>
          <td style="font-size:12.8px;color:#475569;">{esc_html(desc)}</td>
          <td><span class="ws-docs-badge {esc_attr(bcls)}">{esc_html(status)}</span></td>
          <td><a href="{esc_url(href)}" class="ws-btn ws-btn-sm ws-btn-dark">Open →</a></td>
        </tr>
        """
        for cat, fname, spath, desc, status, bcls, href in map_rows
    )

    chapters_html = ""
    for ch in chapters:
        steps_li = "".join(f"<li>{s}</li>" for s in ch["steps"])
        loc_li = "".join(f"<li>{loc}</li>" for loc in ch["locations"])
        chapters_html += f"""
        <article id="{esc_attr(ch['id'])}" class="ws-docs-chapter" data-cat="{esc_attr(ch['cat'])}">
          <div class="ws-docs-chapter-head">
            <div>
              <span class="ws-docs-chapter-num">{esc_html(ch['num'])} · {esc_html(ch['cat_label'])}</span>
              <h3>{esc_html(ch['title'])}</h3>
            </div>
            <a href="{esc_url(ch['cta_href'])}" class="ws-btn ws-btn-sm ws-btn-primary">{esc_html(ch['cta_label'])} →</a>
          </div>
          <div class="ws-docs-live-note"><strong>Live Platform State:</strong> {ch['live_note']}</div>
          <div class="ws-docs-cols">
            <div class="ws-docs-box">
              <h4>How to Use (Step-by-Step User Manual)</h4>
              <ol>{steps_li}</ol>
            </div>
            <div class="ws-docs-box">
              <h4>Where to Find It in Workshop</h4>
              <ul>{loc_li}</ul>
              <div class="ws-docs-tip"><strong>Pro Tip:</strong> {esc_html(ch['tip'])}</div>
            </div>
          </div>
        </article>
        """

    az_html = "".join(
        f"""
        <div class="ws-docs-az-card" data-cat="{esc_attr(cat)}">
          <div style="display:flex;align-items:center;margin-bottom:6px;">
            <span class="ws-docs-az-letter">{esc_html(letter)}</span>
            <strong style="font-size:13.5px;color:#0f172a;">{esc_html(term)}</strong>
          </div>
          <p style="margin:0 0 8px;font-size:12.4px;color:#475569;line-height:1.5;">{esc_html(expl)}</p>
          <a href="{esc_url(href)}" style="font-size:12px;font-weight:600;color:#0284c7;text-decoration:none;">Go to feature →</a>
        </div>
        """
        for letter, term, cat, expl, href in az_items
    )

    body = f"""{DOCS_CSS}
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Docs &amp; A–Z User Manual</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Dynamic Platform Guide, Step-by-Step User Manuals &amp; Complete Feature Location Directory</p>
      </div>
      <div class="ws-tabs" style="margin-bottom:0;">
        <a href="/ws-admin/about" class="ws-tab">About</a>
        <a href="/ws-admin/docs" class="ws-tab is-active">Docs</a>
        <a href="/ws-admin/site-health" class="ws-tab">Site Health</a>
        <a href="/ws-admin/database" class="ws-tab">Database</a>
      </div>
    </div>

    <section class="ws-docs-hero">
      <div class="ws-docs-hero-top">
        <div class="ws-docs-hero-brand">
          <img src="/ws-admin/images/workshop-logo.png" alt="Workshop CMS" />
          <div>
            <h2>Workshop {esc_html(snap['version'])} — Complete Platform Guide &amp; User Manual</h2>
            <p>
              Everything in <strong>{esc_html(snap['site_title'])}</strong> documented dynamically from A to Z: editorial publishing,
              Full Site Editing, Studio app runtime &amp; BaaS models, cPanel <code class="mono" style="color:#7dd3fc;">public_html</code> polyglot hosting,
              multi-engine database tools, hardened auth &amp; session policy, desktop packages, and worldwide Wi-Fi tunneling.
            </p>
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <a href="https://github.com/biswakosh/Workshop#readme" target="_blank" rel="noopener noreferrer" class="ws-btn ws-btn-primary">GitHub README Docs ↗</a>
          <a href="/readme.html" target="_blank" class="ws-btn">Local ReadMe</a>
          <a href="/ws-admin/app-studio" class="ws-btn">Open Studio</a>
          <a href="/ws-admin/public-html" class="ws-btn">Public html</a>
        </div>
      </div>
      <div class="ws-docs-meta-strip">
        <span class="ws-docs-chip">Site: <strong>{esc_html(snap['site_title'])}</strong></span>
        <span class="ws-docs-chip">Theme: <strong>{esc_html(snap['active_theme'])}</strong></span>
        <span class="ws-docs-chip">Database: <strong>{esc_html(db['engine'].upper())} ({par['parity_percent']}% WP Parity)</strong></span>
        <span class="ws-docs-chip">Runtime: <strong>Python {esc_html(snap['python_ver'])} · {esc_html(snap['os_label'])}</strong></span>
        <span class="ws-docs-chip">Signed In: <strong>{esc_html(snap['user_name'])} ({esc_html(snap['user_role'])})</strong></span>
        <span class="ws-docs-chip">Founder: <strong>Delowar Hossen</strong></span>
      </div>
    </section>

    <section class="ws-docs-kpi-grid" aria-label="Live Platform Inventory">
      <a href="#ch-02" class="ws-docs-kpi">
        <div class="ws-docs-kpi-label">Publishing &amp; Media</div>
        <div class="ws-docs-kpi-val">{snap['posts_pub'] + snap['pages_pub']}</div>
        <div class="ws-docs-kpi-sub">{snap['posts_pub']} posts · {snap['pages_pub']} pages · {snap['media_cnt']} media</div>
      </a>
      <a href="#ch-05" class="ws-docs-kpi">
        <div class="ws-docs-kpi-label">Design &amp; Plugins</div>
        <div class="ws-docs-kpi-val">{len(snap['themes'])} / {snap['active_plugins']}</div>
        <div class="ws-docs-kpi-sub">themes · active plugins · {snap['fonts_cnt']} fonts</div>
      </a>
      <a href="#ch-07" class="ws-docs-kpi">
        <div class="ws-docs-kpi-label">Studio &amp; BaaS</div>
        <div class="ws-docs-kpi-val">{len(snap['mounted_apps'])} / {len(snap['collections'])}</div>
        <div class="ws-docs-kpi-sub">mounted apps · BaaS models · {snap['api_keys_cnt']} keys</div>
      </a>
      <a href="#ch-09" class="ws-docs-kpi">
        <div class="ws-docs-kpi-label">Public html Hosting</div>
        <div class="ws-docs-kpi-val">{snap['pub_projects_cnt']}</div>
        <div class="ws-docs-kpi-sub">projects · mode: {esc_html(snap['pub_mode'])} · {snap['pub_domains_cnt']} domains</div>
      </a>
      <a href="#ch-10" class="ws-docs-kpi">
        <div class="ws-docs-kpi-label">Database &amp; Drivers</div>
        <div class="ws-docs-kpi-val">{len(snap['ready_drivers'])} / 6</div>
        <div class="ws-docs-kpi-sub">{db['table_count']} tables · {db['total_rows']} rows · {par['parity_percent']}%</div>
      </a>
      <a href="#ch-11" class="ws-docs-kpi">
        <div class="ws-docs-kpi-label">Security WAF &amp; Cron</div>
        <div class="ws-docs-kpi-val">{'ON' if snap['waf_enabled'] else 'OFF'}</div>
        <div class="ws-docs-kpi-sub">mode: {esc_html(snap['waf_mode'])} · {snap['cron_cnt']} cron jobs</div>
      </a>
    </section>

    <section class="ws-docs-toolbar">
      <div class="ws-docs-search-row">
        <input id="wsDocsSearchInput" type="search" class="ws-docs-search-input" placeholder="Search A–Z manuals, feature locations, database engines, endpoints, or CLI commands..." />
        <button id="wsDocsSearchClear" type="button" class="ws-btn">Reset Filters</button>
        <span id="wsDocsFilterStatus" class="ws-muted" style="font-weight:600;"></span>
      </div>
      <div class="ws-docs-filter-bar" role="tablist" aria-label="Filter Documentation by Category">
        <button type="button" class="ws-docs-filter-btn is-active" data-filter="all">All Modules</button>
        <button type="button" class="ws-docs-filter-btn" data-filter="getting-started">Getting Started</button>
        <button type="button" class="ws-docs-filter-btn" data-filter="publishing">Publishing &amp; Media</button>
        <button type="button" class="ws-docs-filter-btn" data-filter="appearance">Appearance &amp; FSE</button>
        <button type="button" class="ws-docs-filter-btn" data-filter="plugins">Plugins &amp; Bridge</button>
        <button type="button" class="ws-docs-filter-btn" data-filter="studio">Studio, BaaS &amp; OS</button>
        <button type="button" class="ws-docs-filter-btn" data-filter="public-html">Public html &amp; Runtimes</button>
        <button type="button" class="ws-docs-filter-btn" data-filter="database">Database Engine</button>
        <button type="button" class="ws-docs-filter-btn" data-filter="security-api">Users, Security &amp; API</button>
      </div>
    </section>

    <div class="ws-docs-layout">
      <aside class="ws-docs-toc" aria-label="Documentation Index">
        <div class="ws-docs-toc-title">Documentation Index</div>
        <ul class="ws-docs-toc-list">
          {toc_links_html}
        </ul>
      </aside>

      <div>
        <div id="wsDocsEmptyNotice" class="ws-docs-empty">
          <strong>No matching manual sections or features found.</strong>
          <div class="ws-muted" style="margin-top:4px;">Try a broader keyword or click Reset Filters above.</div>
        </div>

        <section id="feature-locator" class="ws-card ws-docs-section">
          <h3 class="ws-card-title">Where Is Every Feature? (Complete Feature Locator Map)</h3>
          <p class="ws-muted" style="margin:-6px 0 14px;">
            Find exact sidebar navigation paths, live runtime status from your active system, and direct one-click links to every subsystem.
          </p>
          <div class="ws-table-wrap">
            <table class="ws-table">
              <thead>
                <tr>
                  <th>Feature / Module</th>
                  <th>Sidebar Path</th>
                  <th>What It Does</th>
                  <th>Live Status</th>
                  <th>Launch</th>
                </tr>
              </thead>
              <tbody>
                {map_rows_html}
              </tbody>
            </table>
          </div>
        </section>

        {chapters_html}

        <section id="endpoint-directory" class="ws-card ws-docs-section">
          <h3 class="ws-card-title">Live Endpoint, API &amp; Terminal Reference</h3>
          <div class="ws-docs-cols">
            <div class="ws-docs-box">
              <h4>Web, CMS &amp; Headless API URLs</h4>
              <ul>
                <li><a href="/" target="_blank" class="mono">/</a> — Live Website / Primary Root (<a href="/?ws_theme_preview=workshop-classic" target="_blank">Docs Theme Preview</a>)</li>
                <li><a href="/ws-admin/" class="mono">/ws-admin/</a> — Admin Dashboard (<code class="mono">/wp-admin/</code> compatible)</li>
                <li><a href="https://github.com/biswakosh/Workshop#readme" target="_blank" rel="noopener noreferrer" class="mono">github.com/biswakosh/Workshop</a> — Official GitHub README &amp; Releases</li>
                <li><a href="/readme.html" target="_blank" class="mono">/readme.html</a> — Offline Setup &amp; Quick Start Guide</li>
                <li><a href="/ws-json/ws/v2/" target="_blank" class="mono">/ws-json/ws/v2/</a> — WordPress-compatible REST API v2</li>
                <li><span class="mono">/ws-json/app/v1/&lt;collection&gt;</span> — Dynamic Studio BaaS REST CRUD</li>
                <li><span class="mono">/apps/&lt;slug&gt;/</span> — Mounted Studio Laravel / Python / SPA Portals</li>
                <li><span class="mono">/public_html/&lt;project&gt;/</span> — cPanel Web Hosting Mount (Hybrid Mode)</li>
                <li><a href="/feed/" target="_blank" class="mono">/feed/</a> · <a href="/sitemap.xml" target="_blank" class="mono">/sitemap.xml</a> — RSS &amp; SEO XML Sitemap</li>
              </ul>
            </div>
            <div class="ws-docs-box">
              <h4>CLI Management &amp; Worldwide Tunneling</h4>
              <ul>
                <li><code class="mono">python3 manage.py runserver 0.0.0.0:3000</code> — Start web server</li>
                <li><code class="mono">python3 manage.py initdb</code> — Verify &amp; sync 12 WP + Enterprise tables</li>
                <li><code class="mono">python3 manage.py testdb</code> — Test active database connectivity</li>
                <li><code class="mono">python3 manage.py createsuperuser</code> — Create/update admin with strong password</li>
                <li><code class="mono">python3 Tunnel/tunnel_manager.py --provider cloudflare --port 3000</code> — Instant HTTPS Worldwide Tunnel</li>
                <li><code class="mono">python3 Desktop/build_all.py</code> — Package Windows, macOS &amp; Linux installers</li>
              </ul>
            </div>
          </div>
        </section>

        <section id="az-glossary" class="ws-card ws-docs-section">
          <h3 class="ws-card-title">A–Z Quick Platform Glossary</h3>
          <p class="ws-muted" style="margin:-6px 0 14px;">Alphabetical index of every capability built into Workshop CMS.</p>
          <div class="ws-docs-az-grid">
            {az_html}
          </div>
        </section>
      </div>
    </div>
    {DOCS_JS}
    """
    return render_admin_shell("Docs & User Manual", "dashboard", body, user, notice, error, active_submenu="docs")
