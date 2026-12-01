"""
Workshop Admin Layout & Reusable UI Components (`ws_admin/templates.py`).
Supports Workshop's full sidebar navigation, classic WordPress Admin Color Schemes,
and Login / Register / Password Reset flows.
"""

from typing import Any
from ws_includes.db import get_option, get_user_meta
from ws_includes.formatting import esc_attr, esc_html, esc_url
from ws_includes.hooks import do_action, registry

ADMIN_COLOR_SCHEMES: dict[str, dict[str, str]] = {
    "workshop": {"label": "Workshop Default", "sidebar": "#0f172a", "hover": "#1e293b", "accent": "#b45309", "accent_hover": "#92400e", "subactive": "#fbbf24"},
    "light": {"label": "Light", "sidebar": "#334155", "hover": "#475569", "accent": "#0284c7", "accent_hover": "#0369a1", "subactive": "#38bdf8"},
    "modern": {"label": "Modern", "sidebar": "#1e1e1e", "hover": "#2d2d2d", "accent": "#3858e9", "accent_hover": "#2145e6", "subactive": "#93c5fd"},
    "blue": {"label": "Blue", "sidebar": "#1e3a8a", "hover": "#1d4ed8", "accent": "#096484", "accent_hover": "#075985", "subactive": "#7dd3fc"},
    "coffee": {"label": "Coffee", "sidebar": "#46403c", "hover": "#59524c", "accent": "#c7a589", "accent_hover": "#b08a6c", "subactive": "#fde68a"},
    "ectoplasm": {"label": "Ectoplasm", "sidebar": "#413256", "hover": "#523f6d", "accent": "#a3b745", "accent_hover": "#8ea235", "subactive": "#d9f99d"},
    "midnight": {"label": "Midnight", "sidebar": "#111827", "hover": "#1f2937", "accent": "#e14d43", "accent_hover": "#c8382e", "subactive": "#fca5a5"},
    "ocean": {"label": "Ocean", "sidebar": "#476168", "hover": "#627c83", "accent": "#9ebaa0", "accent_hover": "#84a487", "subactive": "#bbf7d0"},
    "sunrise": {"label": "Sunrise", "sidebar": "#b43c38", "hover": "#cf4944", "accent": "#dd823b", "accent_hover": "#c56b26", "subactive": "#fef08a"},
}


def render_admin_shell(
    page_title: str,
    active_menu: str,
    content_html: str,
    current_user: dict[str, Any],
    notice: str = "",
    error: str = "",
    active_submenu: str = "",
) -> str:
    site_title = str(get_option("blogname", "Workshop"))
    scheme_key = str(get_user_meta(current_user["ID"], "admin_color", "workshop") or "workshop")
    scheme = ADMIN_COLOR_SCHEMES.get(scheme_key, ADMIN_COLOR_SCHEMES["workshop"])

    plugin_notices = [str(x) for x in do_action("admin_notices") if x]
    notice_html = ""
    if notice:
        notice_html += f'<div class="ws-notice ws-notice-success" role="status">{esc_html(notice)}</div>'
    if error:
        notice_html += f'<div class="ws-notice ws-notice-error" role="alert">{esc_html(error)}</div>'
    if plugin_notices and active_menu == "dashboard":
        notice_html += f'<div class="ws-notice ws-notice-info">{esc_html(plugin_notices[0])}</div>'

    nav_groups = [
        ("dashboard", "Dashboard", "/ws-admin/", [
            ("dashboard", "Home", "/ws-admin/"),
            ("about", "About Workshop", "/ws-admin/about"),
            ("site-health", "Site Health", "/ws-admin/site-health"),
        ]),
        ("posts", "Posts", "/ws-admin/edit", [
            ("all-posts", "All Posts", "/ws-admin/edit"),
            ("new-post", "Add New Post", "/ws-admin/post-new"),
            ("categories", "Categories", "/ws-admin/edit-tags?taxonomy=category"),
            ("tags", "Tags", "/ws-admin/edit-tags?taxonomy=post_tag"),
        ]),
        ("media", "Media", "/ws-admin/upload", [
            ("library", "Library", "/ws-admin/upload"),
        ]),
        ("pages", "Pages", "/ws-admin/edit?post_type=page", [
            ("all-pages", "All Pages", "/ws-admin/edit?post_type=page"),
            ("new-page", "Add New Page", "/ws-admin/post-new?post_type=page"),
        ]),
        ("comments", "Comments", "/ws-admin/edit-comments", []),
        ("appearance", "Appearance", "/ws-admin/themes", [
            ("themes", "Themes", "/ws-admin/themes"),
            ("theme-install", "Add New Theme", "/ws-admin/theme-install"),
            ("site-editor", "Site Editor (FSE)", "/ws-admin/site-editor"),
            ("font-library", "Font Library", "/ws-admin/font-library"),
            ("customize", "Customize", "/ws-admin/customize"),
            ("custom-header", "Header & Background", "/ws-admin/custom-header"),
            ("widgets", "Widgets", "/ws-admin/widgets"),
            ("menus", "Menus", "/ws-admin/nav-menus"),
            ("theme-editor", "Theme File Editor", "/ws-admin/theme-editor"),
        ]),
        ("plugins", "Plugins", "/ws-admin/plugins", [
            ("installed-plugins", "Installed Plugins", "/ws-admin/plugins"),
            ("plugin-install", "Add New Plugin", "/ws-admin/plugin-install"),
            ("plugin-editor", "Plugin File Editor", "/ws-admin/plugin-editor"),
        ]),
        ("app-studio", "App Studio", "/ws-admin/app-studio", [
            ("app-studio", "App Runtime (Laravel / Py)", "/ws-admin/app-studio"),
            ("baas-models", "Backend Data Models", "/ws-admin/baas-models"),
            ("app-builder", "Desktop & OS Builder", "/ws-admin/app-builder"),
            ("api-keys", "API Keys & Webhooks", "/ws-admin/api-keys"),
        ]),
        ("users", "Users", "/ws-admin/users", [
            ("all-users", "All Users", "/ws-admin/users"),
            ("user-new", "Add New User", "/ws-admin/user-new"),
            ("profile", "Profile", "/ws-admin/profile"),
        ]),
        ("tools", "Tools", "/ws-admin/tools", [
            ("tools-home", "Available Tools", "/ws-admin/tools"),
            ("database", "Database Manager", "/ws-admin/database"),
            ("import", "Import (WXR)", "/ws-admin/import"),
            ("export", "Export (WXR)", "/ws-admin/export"),
            ("site-health", "Site Health", "/ws-admin/site-health"),
            ("cron", "Scheduled Cron", "/ws-admin/cron"),
            ("links", "Links Manager", "/ws-admin/link-manager"),
            ("export-personal-data", "Export Personal Data", "/ws-admin/export-personal-data"),
            ("erase-personal-data", "Erase Personal Data", "/ws-admin/erase-personal-data"),
        ]),
        ("settings", "Settings", "/ws-admin/options-general", [
            ("general", "General", "/ws-admin/options-general"),
            ("setup-config", "Database & Setup", "/ws-admin/setup-config"),
            ("writing", "Writing", "/ws-admin/options-writing"),
            ("reading", "Reading", "/ws-admin/options-reading"),
            ("discussion", "Discussion", "/ws-admin/options-discussion"),
            ("media", "Media", "/ws-admin/options-media"),
            ("permalinks", "Permalinks", "/ws-admin/options-permalink"),
            ("privacy", "Privacy", "/ws-admin/options-privacy"),
            ("security", "Security", "/ws-admin/security"),
            ("connectors", "Connectors", "/ws-admin/options-connectors"),
        ]),
    ]

    for pm in registry.admin_menus:
        nav_groups.append((pm["menu_slug"], pm["menu_title"], f"/ws-admin/plugin-page?slug={esc_attr(pm['menu_slug'])}", []))

    sidebar_items = []
    for key, label, href, subs in nav_groups:
        is_active = active_menu == key
        sub_html = ""
        if subs and is_active:
            sub_links = "".join(
                f'<a href="{esc_url(shref)}" class="ws-subnav-link {"is-current" if active_submenu == skey else ""}">{esc_html(slabel)}</a>'
                for skey, slabel, shref in subs
            )
            sub_html = f'<div class="ws-subnav">{sub_links}</div>'
        sidebar_items.append(
            f'<div class="ws-nav-group">'
            f'<a href="{esc_url(href)}" class="ws-nav-link {"is-active" if is_active else ""}">{esc_html(label)}</a>'
            f'{sub_html}'
            f'</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_html(page_title)} ‹ {esc_html(site_title)} — Workshop Admin</title>
  <link rel="icon" type="image/png" href="/public/assets/aistudio/workshop_ms_8a71a585.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --ws-bg: #f8fafc;
      --ws-surface: #ffffff;
      --ws-border: #e2e8f0;
      --ws-ink: #0f172a;
      --ws-muted: #64748b;
      --ws-sidebar: {scheme['sidebar']};
      --ws-sidebar-hover: {scheme['hover']};
      --ws-accent: {scheme['accent']};
      --ws-accent-hover: {scheme['accent_hover']};
      --ws-subactive: {scheme['subactive']};
      --ws-danger: #dc2626;
      --ws-success: #15803d;
    }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: 'DM Sans', system-ui, -apple-system, sans-serif;
      background: var(--ws-bg);
      color: var(--ws-ink);
      font-size: 14px;
      line-height: 1.5;
    }}
    h1, h2, h3, h4 {{
      font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
      letter-spacing: -0.02em;
      margin-top: 0;
    }}
    .mono, .tabular-nums {{
      font-family: 'JetBrains Mono', monospace;
      font-variant-numeric: tabular-nums;
    }}
    .ws-topbar {{
      height: 48px;
      background: var(--ws-sidebar);
      color: #f8fafc;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 20px;
      position: sticky;
      top: 0;
      z-index: 50;
      border-bottom: 1px solid rgba(255,255,255,0.08);
    }}
    .ws-topbar a {{
      color: #e2e8f0;
      text-decoration: none;
      font-size: 13px;
      font-weight: 500;
      padding: 6px 10px;
      border-radius: 6px;
      white-space: nowrap;
    }}
    .ws-topbar a:hover {{ background: var(--ws-sidebar-hover); color: #fff; }}
    .ws-layout {{
      display: flex;
      min-height: calc(100vh - 48px);
    }}
    .ws-sidebar {{
      width: 228px;
      flex-shrink: 0;
      background: var(--ws-sidebar);
      color: #cbd5e1;
      padding: 16px 10px 32px;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }}
    .ws-nav-link {{
      display: block;
      padding: 9px 12px;
      border-radius: 6px;
      color: #e2e8f0;
      text-decoration: none;
      font-weight: 500;
      font-size: 13.5px;
      transition: background 140ms ease, color 140ms ease;
    }}
    .ws-nav-link:hover {{ background: var(--ws-sidebar-hover); color: #fff; }}
    .ws-nav-link.is-active {{ background: var(--ws-accent); color: #fff; font-weight: 600; }}
    .ws-subnav {{
      padding: 4px 0 6px 14px;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }}
    .ws-subnav-link {{
      display: block;
      padding: 5px 10px;
      border-radius: 5px;
      color: #cbd5e1;
      text-decoration: none;
      font-size: 12.5px;
    }}
    .ws-subnav-link:hover {{ color: #fff; }}
    .ws-subnav-link.is-current {{ color: var(--ws-subactive); font-weight: 600; }}
    .ws-main {{
      flex: 1;
      min-width: 0;
      padding: 28px 32px 48px;
      max-width: 1360px;
    }}
    .ws-page-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 16px;
      margin-bottom: 22px;
    }}
    .ws-page-title {{
      font-size: 24px;
      font-weight: 700;
      margin: 0;
    }}
    .ws-card {{
      background: var(--ws-surface);
      border: 1px solid var(--ws-border);
      border-radius: 8px;
      padding: 20px 22px;
    }}
    .ws-card-title {{
      font-size: 15px;
      font-weight: 700;
      margin: 0 0 14px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--ws-border);
    }}
    .ws-grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 20px; }}
    .ws-grid-3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px; }}
    .ws-grid-4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; }}
    .ws-btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      padding: 8px 15px;
      border-radius: 6px;
      border: 1px solid var(--ws-border);
      background: #fff;
      color: var(--ws-ink);
      font-family: inherit;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
      white-space: nowrap;
      transition: background 140ms ease, border-color 140ms ease;
    }}
    .ws-btn:hover {{ background: #f1f5f9; border-color: #cbd5e1; }}
    .ws-btn-primary {{
      background: var(--ws-accent);
      border-color: var(--ws-accent);
      color: #fff;
    }}
    .ws-btn-primary:hover {{ background: var(--ws-accent-hover); border-color: var(--ws-accent-hover); color: #fff; }}
    .ws-btn-dark {{
      background: #0f172a;
      border-color: #0f172a;
      color: #fff;
    }}
    .ws-btn-dark:hover {{ background: #1e293b; color: #fff; }}
    .ws-btn-danger {{ color: var(--ws-danger); border-color: #fecaca; background: #fff; }}
    .ws-btn-danger:hover {{ background: #fef2f2; }}
    .ws-btn-sm {{ padding: 5px 10px; font-size: 12px; }}
    .ws-input, .ws-select, .ws-textarea {{
      width: 100%;
      padding: 8px 11px;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      font: inherit;
      background: #fff;
      color: var(--ws-ink);
    }}
    .ws-input:focus, .ws-select:focus, .ws-textarea:focus {{
      outline: 2px solid rgba(180, 83, 9, 0.25);
      border-color: var(--ws-accent);
    }}
    .ws-label {{
      display: block;
      font-size: 13px;
      font-weight: 600;
      margin-bottom: 5px;
      color: #334155;
    }}
    .ws-field {{ margin-bottom: 15px; }}
    .ws-table-wrap {{
      background: #fff;
      border: 1px solid var(--ws-border);
      border-radius: 8px;
      overflow-x: auto;
    }}
    table.ws-table {{
      width: 100%;
      border-collapse: collapse;
      text-align: left;
    }}
    table.ws-table th {{
      padding: 10px 14px;
      font-size: 12px;
      font-weight: 600;
      color: #475569;
      background: #f8fafc;
      border-bottom: 1px solid var(--ws-border);
      white-space: nowrap;
    }}
    table.ws-table td {{
      padding: 11px 14px;
      border-bottom: 1px solid #f1f5f9;
      vertical-align: top;
    }}
    table.ws-table tr:last-child td {{ border-bottom: none; }}
    table.ws-table tbody tr:hover {{ background: #f8fafc; }}
    .ws-row-actions {{
      margin-top: 4px;
      font-size: 12px;
      color: var(--ws-muted);
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .ws-row-actions a, .ws-row-actions button {{
      color: #475569;
      text-decoration: none;
      background: none;
      border: none;
      padding: 0;
      font: inherit;
      cursor: pointer;
    }}
    .ws-row-actions a:hover, .ws-row-actions button:hover {{ color: var(--ws-accent); text-decoration: underline; }}
    .ws-tabs {{
      display: inline-flex;
      gap: 4px;
      padding: 4px;
      background: #e2e8f0;
      border-radius: 8px;
      margin-bottom: 16px;
    }}
    .ws-tab {{
      padding: 6px 12px;
      border-radius: 6px;
      font-size: 13px;
      font-weight: 500;
      color: #475569;
      text-decoration: none;
      white-space: nowrap;
    }}
    .ws-tab.is-active {{ background: #fff; color: var(--ws-ink); font-weight: 600; }}
    .ws-notice {{
      padding: 11px 16px;
      border-radius: 6px;
      margin-bottom: 18px;
      font-size: 13.5px;
      font-weight: 500;
      border: 1px solid;
    }}
    .ws-notice-success {{ background: #f0fdf4; border-color: #bbf7d0; color: #166534; }}
    .ws-notice-error {{ background: #fef2f2; border-color: #fecaca; color: #991b1b; }}
    .ws-notice-info {{ background: #fffbeb; border-color: #fde68a; color: #92400e; }}
    .ws-muted {{ color: var(--ws-muted); font-size: 12.5px; }}
    @media (max-width: 820px) {{
      .ws-layout {{ flex-direction: column; }}
      .ws-sidebar {{ width: 100%; flex-direction: row; overflow-x: auto; padding: 10px; }}
      .ws-subnav {{ display: none; }}
      .ws-main {{ padding: 18px 16px; }}
    }}
  </style>
</head>
<body>
  <header class="ws-topbar">
    <div style="display:flex;align-items:center;gap:10px;">
      <a href="/ws-admin/" style="display:flex;align-items:center;gap:9px;font-weight:700;font-family:'Plus Jakarta Sans',sans-serif;padding-left:2px;">
        <img src="/public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop" style="width:28px;height:28px;object-fit:contain;filter:drop-shadow(0 0 8px rgba(56,189,248,0.6));" />
        <span style="font-size:15px;letter-spacing:-0.01em;">Workshop</span>
      </a>
      <a href="/" target="_blank" rel="noopener">Visit Site ↗</a>
      <a href="/ws-admin/post-new">+ New Post</a>
      <a href="/ws-admin/site-editor">Site Editor</a>
    </div>
    <div style="display:flex;align-items:center;gap:10px;">
      <a href="/ws-admin/profile">Howdy, {esc_html(current_user.get('display_name', 'Admin'))}</a>
      <a href="/ws-login?action=logout">Log Out</a>
    </div>
  </header>
  <div class="ws-layout">
    <aside class="ws-sidebar" aria-label="Workshop Admin Navigation">
      {''.join(sidebar_items)}
    </aside>
    <main class="ws-main">
      {notice_html}
      {content_html}
    </main>
  </div>
  <script>
    (function() {{
      var sid = {repr(current_user.get("_session_id", ""))};
      if (sid) {{
        try {{ sessionStorage.setItem("ws_sid", sid); }} catch (e) {{}}
      }} else {{
        try {{ sid = sessionStorage.getItem("ws_sid") || ""; }} catch (e) {{}}
      }}
      if (!sid) return;
      document.querySelectorAll('a[href^="/ws-admin"], a[href^="/wp-admin"]').forEach(function(a) {{
        var href = a.getAttribute('href');
        if (!href || href.indexOf('ws_sid=') !== -1) return;
        a.setAttribute('href', href + (href.indexOf('?') === -1 ? '?' : '&') + 'ws_sid=' + encodeURIComponent(sid));
      }});
      document.querySelectorAll('form').forEach(function(f) {{
        var act = f.getAttribute('action') || '';
        if (act.indexOf('/ws-admin') === 0 || act.indexOf('/wp-admin') === 0 || !act) {{
          if (act.indexOf('ws_sid=') === -1) {{
            f.setAttribute('action', (act || window.location.pathname) + ((act || window.location.pathname).indexOf('?') === -1 ? '?' : '&') + 'ws_sid=' + encodeURIComponent(sid));
          }}
        }}
      }});
    }})();
  </script>
</body>
</html>"""


def render_login_page(
    site_title: str,
    error: str = "",
    message: str = "",
    redirect_to: str = "/ws-admin/",
    mode: str = "login",
    reset_key: str = "",
) -> str:
    err_html = f'<div style="background:#fef2f2;border:1px solid #fecaca;color:#991b1b;padding:10px 14px;border-radius:6px;margin-bottom:16px;font-size:13px;">{esc_html(error)}</div>' if error else ""
    msg_html = f'<div style="background:#f0fdf4;border:1px solid #bbf7d0;color:#166534;padding:10px 14px;border-radius:6px;margin-bottom:16px;font-size:13px;">{esc_html(message)}</div>' if message else ""

    if mode == "register":
        form_html = """
        <form method="post" action="/ws-login?action=register">
          <label for="reg_user">Username</label>
          <input id="reg_user" type="text" name="user_login" required />
          <label for="reg_email">Email</label>
          <input id="reg_email" type="email" name="user_email" required />
          <label for="reg_pass">Password</label>
          <input id="reg_pass" type="password" name="user_pass" required />
          <button type="submit" class="btn-primary">Register</button>
        </form>
        <p style="text-align:center;margin:14px 0 0;font-size:13px;"><a href="/ws-login" style="color:#b45309;text-decoration:none;">Already have an account? Log In</a></p>
        """
    elif mode == "lostpassword":
        form_html = """
        <form method="post" action="/ws-login?action=lostpassword">
          <label for="lost_user">Username or Email Address</label>
          <input id="lost_user" type="text" name="user_login" required />
          <button type="submit" class="btn-primary">Get New Password</button>
        </form>
        <p style="text-align:center;margin:14px 0 0;font-size:13px;"><a href="/ws-login" style="color:#b45309;text-decoration:none;">← Back to Log In</a></p>
        """
    elif mode == "rp":
        form_html = f"""
        <form method="post" action="/ws-login?action=rp">
          <input type="hidden" name="key" value="{esc_attr(reset_key)}" />
          <label for="rp_pass">New Password</label>
          <input id="rp_pass" type="password" name="new_pass" required />
          <button type="submit" class="btn-primary">Save Password</button>
        </form>
        """
    else:
        form_html = f"""
        <form method="post" action="/ws-login">
          <input type="hidden" name="redirect_to" value="{esc_attr(redirect_to)}" />
          <label for="user_login">Username or Email Address</label>
          <input id="user_login" type="text" name="log" value="admin" required />
          <label for="user_pass">Password</label>
          <input id="user_pass" type="password" name="pwd" value="workshop2026" required />
          <button type="submit" class="btn-primary">Log In</button>
        </form>
        <form method="post" action="/ws-login">
          <input type="hidden" name="redirect_to" value="{esc_attr(redirect_to)}" />
          <input type="hidden" name="log" value="admin" />
          <input type="hidden" name="pwd" value="workshop2026" />
          <button type="submit" class="btn-demo">Quick Demo Sign-In (Admin)</button>
        </form>
        <p style="display:flex;justify-content:space-between;margin:14px 0 0;font-size:12.5px;">
          <a href="/ws-login?action=register" style="color:#475569;text-decoration:none;">Register</a>
          <a href="/ws-login?action=lostpassword" style="color:#475569;text-decoration:none;">Lost your password?</a>
        </p>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Log In ‹ {esc_html(site_title)} — Workshop</title>
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600&family=Plus+Jakarta+Sans:wght@700;800&display=swap" rel="stylesheet" />
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      background: #f1f5f9;
      font-family: 'DM Sans', system-ui, sans-serif;
      color: #0f172a;
      padding: 24px;
    }}
    .login-box {{
      width: 100%;
      max-width: 390px;
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 28px 26px;
    }}
    h1 {{ font-family: 'Plus Jakarta Sans', sans-serif; font-size: 20px; margin: 12px 0 4px; text-align: center; }}
    label {{ display: block; font-size: 13px; font-weight: 600; margin-bottom: 5px; color: #334155; }}
    input[type=text], input[type=password], input[type=email] {{
      width: 100%; padding: 9px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font: inherit; margin-bottom: 14px;
    }}
    .btn-primary {{
      width: 100%; padding: 10px 16px; border: none; border-radius: 6px;
      background: #b45309; color: #fff; font: inherit; font-weight: 600; cursor: pointer;
    }}
    .btn-primary:hover {{ background: #92400e; }}
    .btn-demo {{
      width: 100%; padding: 9px 16px; border: 1px solid #cbd5e1; border-radius: 6px;
      background: #f8fafc; color: #0f172a; font: inherit; font-weight: 600; cursor: pointer; margin-top: 10px;
    }}
    .btn-demo:hover {{ background: #e2e8f0; }}
  </style>
</head>
<body>
  <div class="login-box">
    <div style="text-align:center;">
      <img src="/public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop CMS" style="width:76px;height:76px;object-fit:contain;filter:drop-shadow(0 0 12px rgba(56,189,248,0.5));margin:0 auto 4px;" />
      <h1>Sign in to {esc_html(site_title)}</h1>
      <p style="margin:0 0 18px;font-size:13px;color:#64748b;">Workshop CMS Administration</p>
    </div>
    {err_html}{msg_html}
    {form_html}
    <p style="text-align:center;margin:16px 0 0;font-size:13px;">
      <a href="/" style="color:#475569;text-decoration:none;">← Back to {esc_html(site_title)}</a>
    </p>
  </div>
  <script>
    if (window.location.search.indexOf("loggedout=true") !== -1) {{
      try {{ sessionStorage.removeItem("ws_sid"); }} catch (e) {{}}
    }}
  </script>
</body>
</html>"""
