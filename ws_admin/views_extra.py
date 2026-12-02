"""
Extended Workshop Admin Views (`ws_admin/views_extra.py`).
Implements Revisions, Full Site Editor (FSE), Font Library, Theme Install,
Custom Header & Background, Scheduled Cron, and Links Manager.
"""

import os
import re
from pathlib import Path
from typing import Any

import ws_config
from ws_admin.templates import render_admin_shell
from ws_compat.theme_engine import get_theme_fonts, list_themes
from ws_includes.db import (
    get_option,
    get_post_meta,
    get_post_revisions,
    update_option,
    update_post_meta,
    wsdb,
)
from ws_includes.formatting import esc_attr, esc_html, esc_url, format_date, now_iso
from ws_includes.hooks import ws_get_scheduled_events
from ws_includes.query import WS_Query, get_post_by_id


def view_revisions(post_id: int, user: dict[str, Any], notice: str, error: str) -> str:
    post = get_post_by_id(post_id)
    revs = get_post_revisions(post_id)
    rows = ""
    for r in revs:
        rows += f"""
        <tr>
          <td class="tabular-nums">#{r['ID']}</td>
          <td><strong>{esc_html(r['post_title'])}</strong></td>
          <td>{esc_html(r.get('author_name') or 'Admin')}</td>
          <td class="tabular-nums">{esc_html(format_date(r['post_date'], '%Y-%m-%d %H:%M'))}</td>
          <td><a href="/ws-admin/revision?post={post_id}&restore_rev={r['ID']}" class="ws-btn ws-btn-sm ws-btn-primary">Restore This Revision</a></td>
        </tr>
        """
    if not rows:
        rows = '<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:24px;">No revisions recorded yet. Updating this item creates a revision snapshot automatically.</td></tr>'

    title = post["post_title"] if post else f"Post #{post_id}"
    menu_key = "pages" if (post and post["post_type"] == "page") else "posts"
    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Revisions: {esc_html(title)}</h1>
      <a href="/ws-admin/post?post={post_id}" class="ws-btn">← Back to Editor</a>
    </div>
    <div class="ws-table-wrap">
      <table class="ws-table">
        <thead><tr><th>Rev ID</th><th>Title Snapshot</th><th>Author</th><th>Saved At</th><th>Action</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    """
    return render_admin_shell("Revisions", menu_key, body, user, notice, error)


def view_site_editor(theme_slug: str, rel_file: str, user: dict[str, Any], notice: str, error: str) -> str:
    theme_dir = ws_config.WS_THEMES_DIR / theme_slug
    templates_list: list[str] = []
    if theme_dir.is_dir():
        for folder in ("templates", "parts"):
            sub_dir = theme_dir / folder
            if sub_dir.is_dir():
                for f in sorted(sub_dir.glob("*.html")):
                    templates_list.append(f"{folder}/{f.name}")
        if (theme_dir / "theme.json").exists():
            templates_list.append("theme.json")

    if not rel_file or rel_file not in templates_list:
        rel_file = templates_list[0] if templates_list else "theme.json"

    target = theme_dir / rel_file
    content = target.read_text(encoding="utf-8", errors="ignore") if target.is_file() else ""
    nav_links = "".join(
        f'<a href="/ws-admin/site-editor?file={esc_attr(f)}" style="display:block;padding:7px 10px;border-radius:6px;text-decoration:none;font-size:12.5px;margin-bottom:4px;{"background:#fffbeb;color:#b45309;font-weight:600;" if f == rel_file else "color:#334155;"}">{esc_html(f)}</a>'
        for f in templates_list
    )
    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Full Site Editor (FSE): {esc_html(theme_slug)}</h1>
      <a href="/" target="_blank" class="ws-btn">View Live Site ↗</a>
    </div>
    <div style="display:grid;grid-template-columns:230px minmax(0,1fr);gap:20px;align-items:start;">
      <div class="ws-card">
        <h3 class="ws-card-title">Templates &amp; Parts</h3>
        {nav_links or '<p class="ws-muted">Classic PHP theme active — switch to a Block Theme or use Theme File Editor.</p>'}
      </div>
      <div style="display:grid;gap:20px;">
        <form method="post" action="/ws-admin/site-editor?file={esc_attr(rel_file)}" class="ws-card">
          <input type="hidden" name="file" value="{esc_attr(rel_file)}" />
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <span class="ws-label mono" style="margin:0;">{esc_html(rel_file)}</span>
            <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm">Save Template</button>
          </div>
          <textarea name="newcontent" rows="14" class="ws-textarea mono" style="font-size:12.5px;">{esc_html(content)}</textarea>
        </form>
        <div class="ws-card" style="padding:0;overflow:hidden;">
          <div style="padding:10px 16px;background:#f8fafc;border-bottom:1px solid #e2e8f0;font-size:12.5px;font-weight:600;">Site Preview</div>
          <iframe src="/" style="width:100%;height:420px;border:none;" title="Site Editor Preview"></iframe>
        </div>
      </div>
    </div>
    """
    return render_admin_shell("Site Editor", "appearance", body, user, notice, error, active_submenu="site-editor")


def view_font_library(user: dict[str, Any], notice: str, error: str) -> str:
    active_slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    fonts = get_theme_fonts(active_slug)
    rows = "".join(
        f'<tr><td><strong>{esc_html(f["name"])}</strong></td>'
        f'<td class="mono">{esc_html(f["fontFamily"])}</td>'
        f'<td class="tabular-nums">{f["faces"]}</td>'
        f'<td>{esc_html(f["source"])}</td></tr>'
        for f in fonts
    )
    if not rows:
        rows = '<tr><td colspan="4" class="ws-muted" style="text-align:center;padding:24px;">Using system / Google font stack.</td></tr>'

    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Font Library</h1></div>
    <div class="ws-card" style="margin-bottom:20px;">
      <h3 class="ws-card-title">Upload Custom Font (.woff2, .woff, .ttf, .otf)</h3>
      <form method="post" action="/ws-admin/font-library" enctype="multipart/form-data" style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
        <input type="file" name="font_file" accept=".woff2,.woff,.ttf,.otf" required />
        <button type="submit" class="ws-btn ws-btn-primary">Install Font</button>
      </form>
    </div>
    <div class="ws-table-wrap">
      <table class="ws-table">
        <thead><tr><th>Font Family</th><th>CSS Declaration</th><th>Faces</th><th>Source</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    """
    return render_admin_shell("Font Library", "appearance", body, user, notice, error, active_submenu="font-library")


def view_theme_install(user: dict[str, Any], notice: str, error: str) -> str:
    themes = list_themes()
    cards = ""
    for t in themes:
        del_btn = (
            ""
            if t["active"]
            else (
                f'<form method="post" action="/ws-admin/themes" style="display:inline;margin:0;" '
                f'onsubmit="return confirm(\'Permanently delete theme {esc_attr(t["name"])}?\');">'
                f'<input type="hidden" name="action" value="delete_theme" />'
                f'<input type="hidden" name="theme" value="{esc_attr(t["slug"])}" />'
                f'<button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">Delete</button>'
                f'</form>'
            )
        )
        cards += f"""
        <div class="ws-card">
          <h3 class="ws-card-title">{esc_html(t['name'])}</h3>
          <p class="ws-muted">{esc_html(t['engine'])} · Version {esc_html(t['version'])}</p>
          <p style="font-size:13px;color:#475569;">{esc_html((t['description'] or '')[:120])}</p>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
            <a href="/ws-admin/themes?activate={esc_attr(t['slug'])}" class="ws-btn ws-btn-sm {'ws-btn-dark' if t['active'] else 'ws-btn-primary'}">{'Active' if t['active'] else 'Activate'}</a>
            {del_btn}
          </div>
        </div>
        """
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Add Themes</h1></div>
    <div class="ws-card" style="margin-bottom:20px;">
      <h3 class="ws-card-title">Upload WordPress or Workshop Theme (.zip)</h3>
      <form method="post" action="/ws-admin/themes" enctype="multipart/form-data" style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
        <input type="file" name="theme_zip" accept=".zip" required />
        <button type="submit" class="ws-btn ws-btn-primary">Install Now</button>
        <span class="ws-muted">Supports any WordPress Block Theme (FSE) or Classic PHP Theme ZIP package.</span>
      </form>
    </div>
    <div class="ws-grid-3">{cards}</div>
    """
    return render_admin_shell("Add Themes", "appearance", body, user, notice, error, active_submenu="theme-install")


def view_custom_header(user: dict[str, Any], notice: str, error: str) -> str:
    hdr_img = str(get_option("ws_custom_header_image", ""))
    bg_color = str(get_option("ws_custom_background_color", ""))
    bg_img = str(get_option("ws_custom_background_image", ""))
    p = ws_config.WS_TABLE_PREFIX
    media_rows = wsdb.query(f"SELECT ID, post_title, guid FROM {p}posts WHERE post_type = 'attachment' ORDER BY ID DESC")
    opts_hdr = '<option value="">None</option>' + "".join(
        f'<option value="{esc_attr(m["guid"])}" {"selected" if m["guid"] == hdr_img else ""}>{esc_html(m["post_title"])}</option>'
        for m in media_rows
    )
    opts_bg = '<option value="">None</option>' + "".join(
        f'<option value="{esc_attr(m["guid"])}" {"selected" if m["guid"] == bg_img else ""}>{esc_html(m["post_title"])}</option>'
        for m in media_rows
    )
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Custom Header &amp; Background</h1></div>
    <div class="ws-card" style="max-width:620px;">
      <form method="post" action="/ws-admin/custom-header">
        <div class="ws-field">
          <label class="ws-label">Header Banner Image</label>
          <select name="ws_custom_header_image" class="ws-select">{opts_hdr}</select>
        </div>
        <div class="ws-field">
          <label class="ws-label">Background Color Override (leave empty for theme default)</label>
          <input class="ws-input mono" type="text" name="ws_custom_background_color" value="{esc_attr(bg_color)}" placeholder="#ffffff" />
        </div>
        <div class="ws-field">
          <label class="ws-label">Background Image</label>
          <select name="ws_custom_background_image" class="ws-select">{opts_bg}</select>
        </div>
        <button type="submit" class="ws-btn ws-btn-primary">Save Header &amp; Background</button>
      </form>
    </div>
    """
    return render_admin_shell("Header & Background", "appearance", body, user, notice, error, active_submenu="custom-header")


def view_cron(user: dict[str, Any], notice: str, error: str) -> str:
    events = ws_get_scheduled_events()
    rows = "".join(
        f'<tr><td class="mono"><strong>{esc_html(e["hook"])}</strong></td>'
        f'<td>{esc_html(e["recurrence"])}</td>'
        f'<td class="tabular-nums">{e.get("last_run", 0)}</td>'
        f'<td><a href="/ws-admin/cron?run={esc_attr(e["hook"])}" class="ws-btn ws-btn-sm">Run Now</a></td></tr>'
        for e in events
    )
    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Workshop Cron Events</h1>
      <a href="/ws-admin/cron?run_all=1" class="ws-btn ws-btn-primary">Run Due Jobs</a>
    </div>
    <div class="ws-table-wrap">
      <table class="ws-table">
        <thead><tr><th>Hook Name</th><th>Schedule</th><th>Last Run (Epoch)</th><th>Action</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    """
    return render_admin_shell("Scheduled Cron", "tools", body, user, notice, error, active_submenu="cron")


def view_links_manager(user: dict[str, Any], notice: str, error: str) -> str:
    p = ws_config.WS_TABLE_PREFIX
    links = wsdb.query(f"SELECT * FROM {p}links ORDER BY link_id DESC")
    rows = "".join(
        f'<tr><td><strong><a href="{esc_url(lk["link_url"])}" target="_blank">{esc_html(lk["link_name"])}</a></strong>'
        f'<div class="ws-row-actions"><a href="/ws-admin/link-manager?delete={lk["link_id"]}" style="color:#dc2626;">Delete</a></div></td>'
        f'<td class="mono">{esc_html(lk["link_url"])}</td><td>{esc_html(lk["link_description"])}</td></tr>'
        for lk in links
    )
    if not rows:
        rows = '<tr><td colspan="3" class="ws-muted" style="text-align:center;padding:20px;">No links added yet.</td></tr>'
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Links Manager</h1></div>
    <div style="display:grid;grid-template-columns:320px minmax(0,1fr);gap:20px;align-items:start;">
      <div class="ws-card">
        <h3 class="ws-card-title">Add New Link</h3>
        <form method="post" action="/ws-admin/link-manager">
          <div class="ws-field"><label class="ws-label">Name</label><input class="ws-input" type="text" name="link_name" required /></div>
          <div class="ws-field"><label class="ws-label">Web Address (URL)</label><input class="ws-input mono" type="url" name="link_url" placeholder="https://example.org" required /></div>
          <div class="ws-field"><label class="ws-label">Description</label><input class="ws-input" type="text" name="link_description" /></div>
          <button type="submit" class="ws-btn ws-btn-primary">Add Link</button>
        </form>
      </div>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead><tr><th>Name</th><th>URL</th><th>Description</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
    </div>
    """
    return render_admin_shell("Links Manager", "tools", body, user, notice, error, active_submenu="links")
