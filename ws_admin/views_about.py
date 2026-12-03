"""
Workshop About & Platform Overview Screen (`ws_admin/views_about.py`).
"""

from __future__ import annotations

from typing import Any

from ws_admin.templates import render_admin_shell
from ws_admin.views_docs import _collect_platform_snapshot
from ws_includes.formatting import esc_html, esc_url


ABOUT_CSS = """
<style>
  .ws-about-hero {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 65%, #0c4a6e 100%);
    color: #f8fafc;
    border-radius: 10px;
    padding: 26px 28px;
    margin-bottom: 22px;
    border: 1px solid rgba(148, 163, 184, 0.2);
  }
  .ws-about-hero-row {
    display: flex;
    gap: 20px;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
  }
  .ws-about-brand {
    display: flex;
    gap: 18px;
    align-items: center;
    flex: 1;
    min-width: 280px;
  }
  .ws-about-brand img {
    width: 72px;
    height: 72px;
    object-fit: contain;
    flex-shrink: 0;
    filter: drop-shadow(0 0 14px rgba(56, 189, 248, 0.5));
  }
  .ws-about-brand h2 {
    margin: 0 0 5px;
    font-size: 21px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #ffffff;
  }
  .ws-about-kicker {
    font-size: 12.5px;
    color: #94a3b8;
    margin: 0 0 10px;
  }
  .ws-about-lead {
    margin: 16px 0 0;
    padding-top: 14px;
    border-top: 1px solid rgba(255, 255, 255, 0.12);
    color: #e2e8f0;
    font-size: 13.8px;
    line-height: 1.65;
  }
  .ws-about-founder {
    font-size: 13px;
    color: #e2e8f0;
    line-height: 1.5;
  }
  .ws-about-founder strong {
    color: #ffffff;
  }
  .ws-about-specs {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 0;
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    margin-bottom: 22px;
    overflow: hidden;
  }
  .ws-about-spec-cell {
    padding: 15px 18px;
    border-right: 1px solid #f1f5f9;
    border-bottom: 1px solid #f1f5f9;
  }
  .ws-about-spec-label {
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748b;
  }
  .ws-about-spec-val {
    font-size: 17px;
    font-weight: 700;
    color: #0f172a;
    margin: 4px 0 2px;
    font-variant-numeric: tabular-nums;
  }
  .ws-about-spec-sub {
    font-size: 12px;
    color: #475569;
  }
  .ws-about-suite-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
    gap: 0 28px;
  }
  .ws-about-module {
    padding: 16px 0;
    border-bottom: 1px solid #f1f5f9;
  }
  .ws-about-module-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 6px;
  }
  .ws-about-module h4 {
    margin: 0;
    font-size: 14.5px;
    font-weight: 700;
    color: #0f172a;
  }
  .ws-about-module-meta {
    font-size: 12px;
    color: #0369a1;
    font-weight: 600;
    white-space: nowrap;
    text-decoration: none;
  }
  .ws-about-module-meta:hover {
    text-decoration: underline;
  }
  .ws-about-module p {
    margin: 0;
    color: #475569;
    font-size: 13.2px;
    line-height: 1.6;
  }
  .ws-about-list {
    margin: 0;
    padding-left: 18px;
    color: #334155;
    font-size: 13.4px;
    line-height: 1.72;
  }
  .ws-about-list li + li {
    margin-top: 8px;
  }
  .ws-about-footer {
    margin-top: 22px;
    padding: 16px 20px;
    background: #ffffff;
    border: 1px solid var(--ws-border);
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
    font-size: 13px;
    color: #475569;
  }
</style>
"""


def view_about(user: dict[str, Any], notice: str = "", error: str = "") -> str:
    founder_name = "Delowar Hossen"
    founder_title = "Founder & Chief Architect"
    founder_email = "delowarhossenpathan@gmail.com"

    snap = _collect_platform_snapshot(user)
    db = snap["db_stats"]
    par = snap["parity"]
    runtimes_summary = ", ".join(snap["detected_runtimes"][:6]) or "Python Built-in"
    if len(snap["detected_runtimes"]) > 6:
        runtimes_summary += f" +{len(snap['detected_runtimes']) - 6} more"
    desktop_summary = ", ".join(snap["desktop_packages"]) or "Windows / macOS / Linux"

    software_modules = [
        (
            "01. Workshop Core CMS & Editorial Engine",
            f"{snap['posts_pub']} posts · {snap['pages_pub']} pages",
            "/ws-admin/edit",
            "Full-featured publishing engine written in Python with WordPress-compatible posts, pages, Gutenberg blocks, categories, tags, media library, revisions, comments moderation, role-based access control, WXR XML migration, XML sitemaps, and RSS syndication.",
        ),
        (
            "02. Full Site Editing (FSE) & WordPress Bridge",
            f"{len(snap['themes'])} themes · {snap['active_plugins']} active plugins",
            "/ws-admin/site-editor",
            "Supports block themes, theme.json design tokens, visual FSE layout editing, Font Library, Customizer, widgets, navigation menus, inline theme/plugin editors, plus 1-click ZIP installation and PHP compatibility execution.",
        ),
        (
            "03. Studio — App Runtime, BaaS & OS Builder",
            f"{len(snap['mounted_apps'])} apps · {len(snap['collections'])} BaaS models",
            "/ws-admin/app-studio",
            "Unified application studio featuring a Laravel/Blade MVC compatibility bridge, Python microservices, Node/SPA mounts (/apps/<slug>/), 1-click Enterprise Blueprints, dynamic BaaS REST endpoints (/ws-json/app/v1/*), API keys, webhooks, and OS app packaging.",
        ),
        (
            "04. Public html — cPanel Web Hosting & Polyglot Runtime",
            f"{snap['pub_projects_cnt']} projects · mode: {snap['pub_mode']}",
            "/ws-admin/public-html",
            "cPanel-grade File Manager with ZIP upload/extraction, inline code editor, chmod permissions, custom domain/subdomain virtual hosts, and polyglot execution across Python (WSGI/Flask/CGI), Node.js, TypeScript/Bun, PHP & Laravel, C/C++ (GCC/G++), Go, Rust, Ruby, and Perl with managed background services.",
        ),
        (
            "05. Enterprise Database Manager & 6-Engine Layer",
            f"{db['engine'].upper()} · {len(snap['ready_drivers'])}/6 drivers",
            "/ws-admin/database",
            "Unified database console supporting SQLite, MySQL, MariaDB, PostgreSQL, Microsoft SQL Server / Azure SQL, and Oracle Database (Thin Mode) with WordPress 12-table schema parity audit, live row browser/editor, visual schema builder, SQL console with history, saved profiles, and .sql export/import.",
        ),
        (
            "06. Security Shield (WAF) & Privacy Compliance",
            f"WAF {'Active' if snap['waf_enabled'] else 'Paused'} ({snap['waf_mode']})",
            "/ws-admin/security",
            "Real-time Web Application Firewall blocking SQL injection, XSS, directory traversal, and unauthorized direct access to .db/.env/runtime paths—paired with PBKDF2-SHA256 sessions, Application Passwords, threat logs, and GDPR data export/erasure tools.",
        ),
        (
            "07. Standalone Desktop Installers (Win / macOS / Linux)",
            desktop_summary,
            "/ws-admin/app-builder",
            "Pre-packaged self-contained desktop software distributions in Desktop/ for Windows (.exe installer with pre-bundled database drivers and embedded Python), macOS (.dmg bundle), and Linux (.deb & .AppImage) for zero-setup local deployment.",
        ),
        (
            "08. Worldwide Wi-Fi Self-Hosting Tunnel",
            "HTTPS Tunnel Ready" if snap["has_tunnel"] else "Tunnel Tools",
            "/ws-admin/docs#ch-12",
            "Integrated Tunnel controller supporting Cloudflare Quick & Named Tunnels, ngrok, and SSH reverse tunneling to publish locally hosted websites, Studio apps, and public_html domains globally over HTTPS without router port forwarding.",
        ),
        (
            "09. Headless REST API, Cron & Open Ecosystem",
            f"{snap['hooks_actions']} actions · {snap['cron_cnt']} cron jobs",
            "/ws-admin/cron",
            "Standardized /ws-json/ws/v2/ and /wp-json/wp/v2/ REST APIs, XML-RPC interoperability, scheduled Cron manager, CLI administration via manage.py, and Site Health diagnostics.",
        ),
    ]

    modules_html = "".join(
        f"""
        <div class="ws-about-module">
          <div class="ws-about-module-head">
            <h4>{esc_html(title)}</h4>
            <a href="{esc_url(href)}" class="ws-about-module-meta">{esc_html(meta)} →</a>
          </div>
          <p>{esc_html(desc)}</p>
        </div>
        """
        for title, meta, href, desc in software_modules
    )

    body = f"""{ABOUT_CSS}
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">About Workshop {esc_html(snap['version'])}</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Platform Architecture, Founder Credits, Live Environment &amp; Capabilities</p>
      </div>
      <div class="ws-tabs" style="margin-bottom:0;">
        <a href="/ws-admin/about" class="ws-tab is-active">Overview</a>
        <a href="/ws-admin/docs" class="ws-tab">Docs</a>
        <a href="/ws-admin/public-html" class="ws-tab">Public html</a>
        <a href="/ws-admin/app-studio" class="ws-tab">Studio</a>
        <a href="/ws-admin/database" class="ws-tab">Database</a>
        <a href="/ws-admin/site-health" class="ws-tab">Site Health</a>
      </div>
    </div>

    <section class="ws-about-hero">
      <div class="ws-about-hero-row">
        <div class="ws-about-brand">
          <img src="/public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop CMS" />
          <div>
            <h2>Workshop CMS &amp; Polyglot Application Platform</h2>
            <p class="ws-about-kicker">
              Version {esc_html(snap['version'])}
              <span aria-hidden="true"> · </span>Python {esc_html(snap['python_ver'])} ({esc_html(snap['os_label'])})
              <span aria-hidden="true"> · </span>WordPress {esc_html(snap['wp_compat'])} Compatibility
            </p>
            <div class="ws-about-founder">
              <strong>Founder:</strong> {esc_html(founder_name)}
              <span aria-hidden="true"> · </span>{esc_html(founder_title)}
              <span aria-hidden="true"> · </span><span class="mono">{esc_html(founder_email)}</span>
            </div>
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <a href="/ws-admin/docs" class="ws-btn ws-btn-primary">Open Docs &amp; Manual →</a>
          <a href="/ws-admin/credits" class="ws-btn">Credits &amp; License</a>
        </div>
      </div>
      <p class="ws-about-lead">
        <strong>Workshop</strong> is an open-source Content Management System, Full-Stack Application Platform, and cPanel-grade Multi-Language Web Hosting Environment engineered in Python under the GNU General Public License (GPLv2+). Founded by <strong>{esc_html(founder_name)}</strong>, Workshop unites WordPress-compatible publishing, block themes, and plugins with a dynamic Studio runtime, 6-engine database tooling, native desktop packaging, and worldwide Wi-Fi tunneling inside one cohesive dashboard.
      </p>
    </section>

    <section class="ws-about-specs" aria-label="Live System Summary">
      <div class="ws-about-spec-cell">
        <div class="ws-about-spec-label">Active Site &amp; Theme</div>
        <div class="ws-about-spec-val">{esc_html(snap['site_title'])}</div>
        <div class="ws-about-spec-sub">Theme: {esc_html(snap['active_theme'])} · {len(snap['themes'])} installed</div>
      </div>
      <div class="ws-about-spec-cell">
        <div class="ws-about-spec-label">Active Database</div>
        <div class="ws-about-spec-val">{esc_html(db['engine'].upper())} · {par['parity_percent']}%</div>
        <div class="ws-about-spec-sub">{db['table_count']} tables · {len(snap['ready_drivers'])}/6 drivers ready</div>
      </div>
      <div class="ws-about-spec-cell">
        <div class="ws-about-spec-label">Polyglot Runtimes</div>
        <div class="ws-about-spec-val">{len(snap['detected_runtimes'])} Detected</div>
        <div class="ws-about-spec-sub">{esc_html(runtimes_summary)}</div>
      </div>
      <div class="ws-about-spec-cell">
        <div class="ws-about-spec-label">Security &amp; Distribution</div>
        <div class="ws-about-spec-val">WAF {'ON' if snap['waf_enabled'] else 'OFF'}</div>
        <div class="ws-about-spec-sub">{esc_html(desktop_summary)} · Tunnel {'Ready' if snap['has_tunnel'] else 'Available'}</div>
      </div>
    </section>

    <section class="ws-card" style="margin-bottom:22px;">
      <h3 class="ws-card-title">Software Suite &amp; Built-In Subsystems</h3>
      <div class="ws-about-suite-grid">
        {modules_html}
      </div>
    </section>

    <div class="ws-grid-2">
      <section class="ws-card">
        <h3 class="ws-card-title">Strategic Capabilities &amp; Architecture</h3>
        <ul class="ws-about-list">
          <li><strong>Unified Control Plane:</strong> Replaces separate CMS backends, shared hosting cPanels, BaaS APIs, and process supervisors with a single Python-driven control plane.</li>
          <li><strong>Polyglot Hosting Isolation:</strong> Runs static websites, Python/PHP/Laravel web apps, Node.js/Bun services, and compiled C/C++/Go/Rust tools side by side with domain routing and isolated <code>.env</code> secrets.</li>
          <li><strong>Enterprise 6-Engine Portability:</strong> Operates seamlessly across SQLite, MySQL, MariaDB, PostgreSQL, SQL Server, and Oracle Database with 100% WordPress 12-table parity.</li>
          <li><strong>Desktop &amp; Zero-Port-Forward Publishing:</strong> Ships as installable desktop software on Windows, macOS, and Linux, and publishes live via Cloudflare/ngrok tunnels straight from home or office Wi-Fi.</li>
        </ul>
      </section>

      <section class="ws-card">
        <h3 class="ws-card-title">What Workshop Can Be Used For</h3>
        <ul class="ws-about-list">
          <li><strong>Blogs, Newsrooms &amp; Business Websites:</strong> Complete editorial workflow, SEO XML sitemaps, Gutenberg block themes, comments, and multi-author roles.</li>
          <li><strong>Client Hosting &amp; Custom Domain Portals:</strong> Host multiple independent websites or SaaS tools inside <code>public_html</code> mapped to custom domains or subdomains.</li>
          <li><strong>Full-Stack Apps &amp; Headless Mobile Backends:</strong> Power iOS, Android, React, or Vue apps via authenticated <code>/ws-json/ws/v2/</code> and BaaS <code>/ws-json/app/v1/</code> endpoints.</li>
          <li><strong>Offline Desktop Tools &amp; Developer Sandboxes:</strong> Package business portals as native desktop installers or compile and test multi-language code directly from the browser.</li>
        </ul>
      </section>
    </div>

    <footer class="ws-about-footer">
      <div>
        <strong>Workshop CMS {esc_html(snap['version'])}</strong>
        <span aria-hidden="true"> · </span>Open-Source under GNU GPLv2+
        <span aria-hidden="true"> · </span>Founder: {esc_html(founder_name)}
      </div>
      <div style="display:flex;gap:14px;flex-wrap:wrap;">
        <a href="/ws-admin/docs" style="color:#0284c7;text-decoration:none;font-weight:600;">Read Full A–Z Docs →</a>
        <a href="/ws-admin/freedoms" style="color:#475569;text-decoration:none;">Freedoms</a>
        <a href="/ws-admin/privacy" style="color:#475569;text-decoration:none;">Privacy</a>
        <a href="https://github.com/biswakosh/Workshop" target="_blank" rel="noopener" style="color:#475569;text-decoration:none;">GitHub ↗</a>
      </div>
    </footer>
    """
    return render_admin_shell("About Workshop", "dashboard", body, user, notice, error, active_submenu="about")
