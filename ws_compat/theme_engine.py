"""
Workshop Theme Engine (`ws_compat/theme_engine.py`).
Supports Native Workshop Themes, WordPress Block Themes (FSE: theme.json + templates/*.html + patterns/*.php),
and WordPress Classic PHP Themes (*.php).
"""

import io
import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any, Optional

import ws_config
from ws_compat.php_bridge import (
    evaluate_wp_pattern_php,
    parse_theme_headers,
    render_classic_php_theme,
)
from ws_includes.db import get_option
from ws_includes.formatting import esc_attr, esc_html, esc_url, format_date
from ws_includes.hooks import (
    apply_filters,
    do_action,
    do_shortcode,
    render_enqueued_footer_assets,
    render_enqueued_head_assets,
)
from ws_includes.query import WS_Query, get_comments_for_post, get_terms
from ws_admin.views_public_html import get_public_html_settings, list_public_html_projects
from ws_includes.db_manager import get_database_stats, audit_wordpress_parity
from ws_compat.framework_bridge import list_mounted_apps, list_collections
from ws_includes.db_dialects import SUPPORTED_DATABASES, is_driver_available
from ws_admin.icons import db_engine_icon, registrar_icon, tech_icon, ui_icon


def _render_public_html_showcase_html() -> str:
    cfg = get_public_html_settings()
    if not cfg.get("show_on_homepage", True):
        return ""
    projects = list_public_html_projects()
    if not projects:
        return """
        <section class="ws-fw-section alignwide" style="padding-top:2rem;">
          <div class="ws-fw-sec-head">
            <div>
              <p class="ws-fw-kicker">public_html Workspace</p>
              <h2 class="ws-fw-sec-title">Hosted Software &amp; Web Applications</h2>
              <p class="ws-fw-sec-sub">Folder-isolated web apps and services running natively inside <code>public_html</code>.</p>
            </div>
            <a href="/ws-admin/public-html" class="ws-fw-btn-outline">Open File Manager →</a>
          </div>
          <div class="ws-fw-empty">
            <p>No standalone projects hosted in <code>public_html</code> yet. Upload ZIPs or create directories in the cPanel File Manager.</p>
          </div>
        </section>
        """

    cards = ""
    for p in projects:
        kind = "Directory" if p["is_dir"] else ("Archive" if p["is_zip"] else "Static App")
        cards += f"""
        <article class="ws-fw-project-card">
          <div>
            <div class="ws-fw-card-meta">
              <span>{esc_html(kind)}</span>
              <span>·</span>
              <span class="tabular-nums">{p['size_kb']} KB</span>
            </div>
            <h3 class="ws-fw-card-title"><a href="{esc_url(p['url'])}" target="_blank">{esc_html(p['name'])} ↗</a></h3>
            <p class="ws-fw-card-desc">Folder-isolated deployment inside <code>public_html</code> with polyglot runtime &amp; virtual host support.</p>
          </div>
          <div class="ws-fw-card-actions">
            <a href="{esc_url(p['url'])}" target="_blank" class="ws-fw-btn-primary ws-fw-btn-sm">Launch ↗</a>
            <a href="/ws-admin/public-html" class="ws-fw-btn-outline ws-fw-btn-sm">Manage</a>
          </div>
        </article>
        """
    markup = f"""
    <section class="ws-fw-section alignwide" style="padding-top:2.5rem;">
      <div class="ws-fw-sec-head">
        <div>
          <p class="ws-fw-kicker">public_html Workspace</p>
          <h2 class="ws-fw-sec-title">Hosted Software &amp; Web Applications</h2>
          <p class="ws-fw-sec-sub">Folder-isolated web apps and software deployed in your <code>public_html</code> directory.</p>
        </div>
        <a href="/ws-admin/public-html" class="ws-fw-btn-primary">+ Deploy Project</a>
      </div>
      <div class="ws-fw-projects-grid">
        {cards}
      </div>
    </section>
    """
    return markup


def render_framework_landing_showcase(theme_slug: str, site_ctx: dict[str, Any]) -> str:
    """
    Render a compact, fresh, and interactive Framework Landing Page for Workshop.
    Features a compact Hero + Interactive Code Deck, an animated 5-Slide Framework Facilities
    Slideshow with brand/UI SVG icons, and a filterable 8-Pillar Capabilities Grid.
    """
    try:
        db = get_database_stats()
    except Exception:
        db = {"engine": "sqlite", "server_version": "3.x", "storage_size": "1.2 MB", "table_count": 18, "total_rows": 24}

    try:
        par = audit_wordpress_parity()
    except Exception:
        par = {"parity_percent": 100.0, "matched_tables": 12, "total_tables": 12}

    try:
        apps = list_mounted_apps()
    except Exception:
        apps = []

    try:
        cols = list_collections()
    except Exception:
        cols = []

    try:
        pub_proj = list_public_html_projects()
    except Exception:
        pub_proj = []

    drv_count = len(SUPPORTED_DATABASES)

    # Crisp SVG icons for Hero, Slideshow, and Bento Pillars
    ic_check = ui_icon("check", 15, "#b45309")
    ic_post = ui_icon("post", 18, "#b45309")
    ic_palette = ui_icon("palette", 18, "#b45309")
    ic_db = ui_icon("database", 18, "#b45309")
    ic_studio = ui_icon("studio", 18, "#b45309")
    ic_layers = ui_icon("layers", 18, "#b45309")
    ic_folder = ui_icon("folder-open", 18, "#b45309")
    ic_box = ui_icon("box", 18, "#b45309")
    ic_shield = ui_icon("shield", 18, "#b45309")
    ic_activity = ui_icon("activity", 15, "#b45309")
    ic_server = ui_icon("server", 15, "#b45309")
    ic_code = ui_icon("code", 15, "#b45309")
    ic_key = ui_icon("key", 15, "#b45309")
    ic_globe = ui_icon("globe", 15, "#b45309")
    ic_download = ui_icon("download", 15, "currentColor")

    # Tech stack brand icons for Slideshow visuals
    t_laravel = tech_icon("laravel", 28)
    t_react = tech_icon("react", 28)
    t_node = tech_icon("nodejs", 28)
    t_python = tech_icon("python", 28)
    t_android = tech_icon("android-pwa", 28)
    t_php = tech_icon("php", 28)
    t_ts = tech_icon("typescript", 28)
    t_go = tech_icon("go", 28)
    t_rust = tech_icon("rust", 28)

    # Database brand icons
    d_sqlite = db_engine_icon("sqlite", 30)
    d_mysql = db_engine_icon("mysql", 30)
    d_maria = db_engine_icon("mariadb", 30)
    d_pg = db_engine_icon("postgresql", 30)
    d_mssql = db_engine_icon("mssql", 30)
    d_oracle = db_engine_icon("oracle", 30)

    # DNS Registrar icons
    r_cf = registrar_icon("cloudflare", 18)
    r_nc = registrar_icon("namecheap", 18)
    r_gd = registrar_icon("godaddy", 18)
    r_aws = registrar_icon("aws", 18)

    markup = f"""
    <!-- 1. Compact Hero & Interactive Developer Deck -->
    <section id="ws-hero" class="ws-fw-hero alignwide">
      <div class="ws-fw-hero-grid">
        <div class="ws-fw-hero-left">
          <p class="ws-fw-kicker">High-Speed Python Core · Web Applications, SaaS &amp; Full-Stack · v{esc_html(ws_config.WS_VERSION)}</p>

          <h1 class="ws-fw-headline">High-Speed Framework for Web Applications, SaaS &amp; Modern Software.</h1>

          <p class="ws-fw-lead">
            Built for rapid software development — power scalable web applications, multi-tenant SaaS products, enterprise portals &amp; REST APIs, desktop &amp; Android apps, and isolated <code>public_html</code> hosting on 6 SQL engines.
          </p>

          <div class="ws-fw-scope-strip" aria-label="Supported Software Types">
            <span>{ic_globe} Web Applications</span>
            <span>{ic_layers} SaaS Platforms</span>
            <span>{ic_code} REST &amp; BaaS APIs</span>
            <span>{ic_box} Desktop &amp; Android</span>
          </div>

          <div class="ws-fw-hero-actions">
            <a href="/ws-admin/" class="ws-fw-btn-primary">Launch Control Panel →</a>
            <a href="https://github.com/biswakosh/Workshop" target="_blank" rel="noopener noreferrer" class="ws-fw-btn-outline" style="gap:7px;">{ic_download} Download on GitHub</a>
            <a href="#framework-slideshow" class="ws-fw-btn-outline">Interactive Slideshow</a>
          </div>

          <div class="ws-fw-metric-bar tabular-nums">
            <div class="ws-fw-metric-cell">
              <div class="ws-fw-metric-top">{ic_activity}<strong>Sub-1ms</strong></div>
              <span>Rocket Micro-Cache</span>
            </div>
            <div class="ws-fw-metric-cell">
              <div class="ws-fw-metric-top">{ic_db}<strong>{drv_count} Engines</strong></div>
              <span>SQLite to Oracle</span>
            </div>
            <div class="ws-fw-metric-cell">
              <div class="ws-fw-metric-top">{ic_globe}<strong>Web + SaaS</strong></div>
              <span>Apps &amp; BaaS APIs</span>
            </div>
            <div class="ws-fw-metric-cell">
              <div class="ws-fw-metric-top">{ic_folder}<strong>Polyglot</strong></div>
              <span>Apps &amp; cPanel Host</span>
            </div>
          </div>
        </div>

        <!-- Interactive Developer Command Deck -->
        <div class="ws-fw-hero-right">
          <div class="ws-fw-terminal" id="wsFwTerminal">
            <div class="ws-fw-term-bar">
              <div class="ws-fw-term-dots" aria-hidden="true">
                <span class="ws-fw-dot ws-dot-red"></span>
                <span class="ws-fw-dot ws-dot-yellow"></span>
                <span class="ws-fw-dot ws-dot-green"></span>
              </div>
              <span class="ws-fw-term-title">workshop-shell — python3 manage.py</span>
              <button type="button" class="ws-fw-copy-btn" id="wsFwCopyBtn" aria-label="Copy active code snippet">Copy</button>
            </div>

            <div class="ws-fw-term-tabs" role="tablist" aria-label="Terminal Code Switcher">
              <button type="button" class="ws-fw-ttab is-active" data-term="cli">CLI Start</button>
              <button type="button" class="ws-fw-ttab" data-term="fse">FSE Theme</button>
              <button type="button" class="ws-fw-ttab" data-term="classic">Classic PHP</button>
              <button type="button" class="ws-fw-ttab" data-term="baas">BaaS API</button>
              <button type="button" class="ws-fw-ttab" data-term="proxy">Hosting Proxy</button>
            </div>

            <div class="ws-fw-term-body">
              <pre class="ws-fw-term-code is-active" data-term-content="cli"><code><span class="c-comment"># 1. Start the high-speed Workshop server on port 3000</span>
<span class="c-cmd">python3 manage.py runserver 0.0.0.0:3000</span>

<span class="c-comment"># 2. Migrate 12 WordPress-parity + Studio SQL tables</span>
<span class="c-cmd">python3 manage.py migrate</span>

<span class="c-comment"># 3. Publish live HTTPS worldwide via Cloudflare Tunnel</span>
<span class="c-cmd">python3 Tunnel/tunnel_manager.py --provider cloudflare</span></code></pre>

              <pre class="ws-fw-term-code" data-term-content="fse"><code><span class="c-comment">/* ws-content/themes/workshop-studio/theme.json */</span>
&#123;
  <span class="c-key">"$schema"</span>: <span class="c-str">"https://schemas.wp.org/trunk/theme.json"</span>,
  <span class="c-key">"version"</span>: <span class="c-num">3</span>,
  <span class="c-key">"settings"</span>: &#123;
    <span class="c-key">"color"</span>: &#123;
      <span class="c-key">"palette"</span>: [
        &#123; <span class="c-key">"slug"</span>: <span class="c-str">"accent-1"</span>, <span class="c-key">"color"</span>: <span class="c-str">"#B45309"</span> &#125;,
        &#123; <span class="c-key">"slug"</span>: <span class="c-str">"contrast"</span>, <span class="c-key">"color"</span>: <span class="c-str">"#0F172A"</span> &#125;
      ]
    &#125;
  &#125;
&#125;</code></pre>

              <pre class="ws-fw-term-code" data-term-content="classic"><code><span class="c-comment">&lt;?php /* Classic PHP Theme Bridge in Python */ ?&gt;</span>
<span class="c-fn">&lt;?php get_header(); ?&gt;</span>
&lt;main class="content"&gt;
  <span class="c-fn">&lt;?php while ( have_posts() ) : the_post(); ?&gt;</span>
    &lt;h1&gt;<span class="c-fn">&lt;?php the_title(); ?&gt;</span>&lt;/h1&gt;
    &lt;div class="entry"&gt;<span class="c-fn">&lt;?php the_content(); ?&gt;</span>&lt;/div&gt;
  <span class="c-fn">&lt;?php endwhile; ?&gt;</span>
&lt;/main&gt;
<span class="c-fn">&lt;?php get_footer(); ?&gt;</span></code></pre>

              <pre class="ws-fw-term-code" data-term-content="baas"><code><span class="c-comment"># Query dynamic Headless BaaS collection endpoints</span>
<span class="c-cmd">curl -X GET "http://localhost:3000/ws-json/app/v1/customers" \</span>
  -H <span class="c-str">"Authorization: Bearer ws_live_token"</span>

<span class="c-comment"># WordPress REST API v2 native compatibility</span>
<span class="c-cmd">curl -X GET "http://localhost:3000/ws-json/ws/v2/posts"</span></code></pre>

              <pre class="ws-fw-term-code" data-term-content="proxy"><code><span class="c-comment"># public_html/.htaccess isolated folder routing</span>
RewriteEngine On
RewriteCond %&#123;REQUEST_FILENAME&#125; !-f
RewriteRule ^api/(.*)$ http://127.0.0.1:8080/$1 [P,L]

<span class="c-comment"># Polyglot Daemons: PHP, Python, Node, Go, Rust, Ruby</span>
<span class="c-cmd">python3 -m gunicorn app:app --bind 127.0.0.1:8080</span></code></pre>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 2. Interactive Framework Facilities Slideshow (Compact Animated Carousel) -->
    <section id="framework-slideshow" class="ws-fw-section alignwide">
      <div class="ws-fw-sec-head" style="margin-bottom:1.25rem;">
        <div>
          <p class="ws-fw-kicker">Interactive Platform Tour</p>
          <h2 class="ws-fw-sec-title">Complete Framework Facilities at a Glance</h2>
          <p class="ws-fw-sec-sub">Switch through all five core engines powering Workshop CMS, App Studio, and Polyglot Hosting.</p>
        </div>
        <div class="ws-slide-controls">
          <button type="button" class="ws-slide-nav-btn" id="wsSlidePrev" aria-label="Previous slide">← Prev</button>
          <button type="button" class="ws-slide-nav-btn" id="wsSlideToggle" aria-label="Pause or resume slideshow">Pause</button>
          <button type="button" class="ws-slide-nav-btn" id="wsSlideNext" aria-label="Next slide">Next →</button>
        </div>
      </div>

      <div class="ws-slider-shell" id="wsFwSlider">
        <!-- Slide Tab Selectors -->
        <div class="ws-slider-tabs" role="tablist" aria-label="Framework Facility Slides">
          <button type="button" class="ws-stab is-active" data-slide="0">
            {ic_palette}<span>01. CMS &amp; Themes</span>
          </button>
          <button type="button" class="ws-stab" data-slide="1">
            {ic_studio}<span>02. SaaS &amp; App Studio</span>
          </button>
          <button type="button" class="ws-stab" data-slide="2">
            {ic_folder}<span>03. public_html Hosting</span>
          </button>
          <button type="button" class="ws-stab" data-slide="3">
            {ic_db}<span>04. 6-Engine SQL</span>
          </button>
          <button type="button" class="ws-stab" data-slide="4">
            {ic_shield}<span>05. Web APIs, BaaS &amp; Speed</span>
          </button>
        </div>

        <!-- Animated Progress Indicator -->
        <div class="ws-slider-progress" aria-hidden="true">
          <div class="ws-slider-progress-bar" id="wsSlideProgressBar"></div>
        </div>

        <!-- Slides Stage -->
        <div class="ws-slider-stage">
          <!-- Slide 1: CMS & Dual Themes -->
          <div class="ws-slide is-active" data-slide-panel="0">
            <div class="ws-slide-info">
              <div class="ws-slide-meta">{ic_post}<span>Editorial Publishing · 100% WordPress Parity</span></div>
              <h3>WordPress-Compatible Core &amp; Dual Theme Engine</h3>
              <p>Publish articles, pages, taxonomies, and media with native Gutenberg Block Themes (<code>theme.json</code>) or Classic PHP templates rendered seamlessly inside Python.</p>
              <ul class="ws-slide-list">
                <li>{ic_check}<span>12-table WordPress schema with revisions, menus, and widgets</span></li>
                <li>{ic_check}<span>Python action/filter hooks (<code>add_action</code>, shortcodes, plugins)</span></li>
                <li>{ic_check}<span>One-click WXR XML import/export, RSS feeds, and XML sitemaps</span></li>
                <li>{ic_check}<span>Visual Full Site Editor (FSE) and live Theme Customizer</span></li>
              </ul>
              <div class="ws-slide-actions">
                <a href="/ws-admin/site-editor" class="ws-fw-btn-primary ws-fw-btn-sm">Open Site Editor →</a>
                <a href="/ws-admin/edit" class="ws-fw-btn-outline ws-fw-btn-sm">Manage Content</a>
                <a href="https://github.com/biswakosh/Workshop" target="_blank" rel="noopener noreferrer" class="ws-fw-btn-outline ws-fw-btn-sm" style="gap:6px;">{ic_download} Download on GitHub</a>
              </div>
            </div>
            <div class="ws-slide-visual">
              <div class="ws-arch-card">
                <div class="ws-arch-head">
                  <span>Dual Theme &amp; Hook Runtime</span>
                  <span class="ws-arch-stat tabular-nums">{par['parity_percent']}% Schema Match</span>
                </div>
                <div class="ws-arch-grid-2">
                  <div class="ws-arch-tile">
                    <div class="ws-arch-tile-ic">{ic_palette}</div>
                    <strong>FSE Block Engine</strong>
                    <span>theme.json v3 + HTML Templates</span>
                  </div>
                  <div class="ws-arch-tile">
                    <div class="ws-arch-tile-ic">{t_php}</div>
                    <strong>Classic PHP Bridge</strong>
                    <span>the_title(), have_posts(), loops</span>
                  </div>
                  <div class="ws-arch-tile">
                    <div class="ws-arch-tile-ic">{ic_layers}</div>
                    <strong>Plugin Hooks</strong>
                    <span>Actions, Filters &amp; Shortcodes</span>
                  </div>
                  <div class="ws-arch-tile">
                    <div class="ws-arch-tile-ic">{ic_post}</div>
                    <strong>Editorial Workflow</strong>
                    <span>Posts, Media Library &amp; WXR</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Slide 2: Multi-Framework App Studio -->
          <div class="ws-slide" data-slide-panel="1">
            <div class="ws-slide-info">
              <div class="ws-slide-meta">{ic_studio}<span>SaaS &amp; Multi-Stack Software · Subdomains &amp; OS Builds</span></div>
              <h3>SaaS App Studio, Custom Domains &amp; OS Builders</h3>
              <p>Develop, launch, and scale SaaS products, Laravel, React + Vite, Node.js, Python, and Android PWA software on custom subdomains, <code>/apps/&lt;slug&gt;/</code> routes, or your root domain.</p>
              <ul class="ws-slide-list">
                <li>{ic_check}<span>Multi-tenant SaaS templates, <code>.env</code> secrets &amp; instant folder mounts</span></li>
                <li>{ic_check}<span>Subdomain routing with Cloudflare, Namecheap &amp; AWS DNS sync</span></li>
                <li>{ic_check}<span>Ready-to-run web portals, CRM, analytics &amp; mobile PWA starters</span></li>
                <li>{ic_check}<span>Package desktop &amp; mobile builds for Windows, macOS, Linux &amp; Android</span></li>
              </ul>
              <div class="ws-slide-actions">
                <a href="/ws-admin/app-studio" class="ws-fw-btn-primary ws-fw-btn-sm">Launch App Studio →</a>
                <a href="/ws-admin/app-builder" class="ws-fw-btn-outline ws-fw-btn-sm">OS App Builder</a>
              </div>
            </div>
            <div class="ws-slide-visual">
              <div class="ws-arch-card">
                <div class="ws-arch-head">
                  <span>Supported App Runtimes &amp; Registrars</span>
                  <span class="ws-arch-stat tabular-nums">{len(apps)} Active Apps</span>
                </div>
                <div class="ws-stack-row">
                  <div class="ws-stack-item">{t_laravel}<span>Laravel</span></div>
                  <div class="ws-stack-item">{t_react}<span>React</span></div>
                  <div class="ws-stack-item">{t_node}<span>Node.js</span></div>
                  <div class="ws-stack-item">{t_python}<span>Python</span></div>
                  <div class="ws-stack-item">{t_android}<span>Android</span></div>
                </div>
                <div class="ws-arch-divider"></div>
                <div class="ws-arch-subrow">
                  <span class="ws-arch-sublabel">One-Click DNS &amp; Subdomain Sync:</span>
                  <div class="ws-reg-row">
                    <span>{r_cf} Cloudflare</span>
                    <span>{r_nc} Namecheap</span>
                    <span>{r_gd} GoDaddy</span>
                    <span>{r_aws} Route53</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Slide 3: public_html cPanel Hosting -->
          <div class="ws-slide" data-slide-panel="2">
            <div class="ws-slide-info">
              <div class="ws-slide-meta">{ic_folder}<span>Isolated Multi-Folder Hosting · cPanel Style</span></div>
              <h3>public_html File Manager &amp; Polyglot Runtime</h3>
              <p>Host unlimited independent web projects inside isolated folders under <code>public_html/</code> with live file editing, ZIP deploy, virtual hosts, and background daemons.</p>
              <ul class="ws-slide-list">
                <li>{ic_check}<span>Browser File Manager with syntax code editor, upload, ZIP &amp; chmod</span></li>
                <li>{ic_check}<span>Run backend services in PHP, Python, Node.js, TypeScript, Go &amp; Ruby</span></li>
                <li>{ic_check}<span>Per-folder custom document roots, SPA fallbacks &amp; <code>.htaccess</code> rules</span></li>
                <li>{ic_check}<span>Ready-to-inspect live multi-stack test suite inside <code>public_html</code></span></li>
              </ul>
              <div class="ws-slide-actions">
                <a href="/ws-admin/public-html" class="ws-fw-btn-primary ws-fw-btn-sm">Open File Manager →</a>
                <a href="/ws-admin/public-html?tab=runtime" class="ws-fw-btn-outline ws-fw-btn-sm">Polyglot Runtime</a>
              </div>
            </div>
            <div class="ws-slide-visual">
              <div class="ws-arch-card">
                <div class="ws-arch-head">
                  <span>Polyglot Execution &amp; Folder Isolation</span>
                  <span class="ws-arch-stat tabular-nums">{len(pub_proj)} Hosted Folders</span>
                </div>
                <div class="ws-stack-row">
                  <div class="ws-stack-item">{t_php}<span>PHP 8</span></div>
                  <div class="ws-stack-item">{t_python}<span>Python</span></div>
                  <div class="ws-stack-item">{t_ts}<span>TypeScript</span></div>
                  <div class="ws-stack-item">{t_go}<span>Go</span></div>
                  <div class="ws-stack-item">{t_rust}<span>Rust</span></div>
                </div>
                <div class="ws-arch-divider"></div>
                <div class="ws-folder-preview">
                  <div class="ws-fp-line">{ic_folder}<code>public_html/</code><span>Multi-tenant web root</span></div>
                  <div class="ws-fp-line ws-fp-indent">{ic_code}<code>demo-live-suite/</code><span>Live runtime verification</span></div>
                  <div class="ws-fp-line ws-fp-indent">{ic_server}<code>.htaccess</code><span>Apache-compatible rewrites</span></div>
                </div>
              </div>
            </div>
          </div>

          <!-- Slide 4: 6-Engine SQL & Project Databases -->
          <div class="ws-slide" data-slide-panel="3">
            <div class="ws-slide-info">
              <div class="ws-slide-meta">{ic_db}<span>Multi-Dialect Data Layer · Zero-Config Project DBs</span></div>
              <h3>6 SQL Engines &amp; Auto-Provisioned Project Databases</h3>
              <p>Run Workshop Core on WAL-tuned SQLite or connect external MySQL, MariaDB, PostgreSQL, SQL Server, and Oracle servers — with isolated databases auto-created per project.</p>
              <ul class="ws-slide-list">
                <li>{ic_check}<span>Automatic SQLite DB provisioning + <code>DATABASE_URL</code> for every project</span></li>
                <li>{ic_check}<span>Interactive SQL Studio with table designer, inline row editor &amp; query console</span></li>
                <li>{ic_check}<span>WAL mode, 64MB memory page cache &amp; performance indexes pre-tuned</span></li>
                <li>{ic_check}<span>One-click <code>.sql</code> dump export/import with automatic prefix remapping</span></li>
              </ul>
              <div class="ws-slide-actions">
                <a href="/ws-admin/database?tab=projects" class="ws-fw-btn-primary ws-fw-btn-sm">Open Project SQL Studio →</a>
                <a href="/ws-admin/database" class="ws-fw-btn-outline ws-fw-btn-sm">Core DB Manager</a>
              </div>
            </div>
            <div class="ws-slide-visual">
              <div class="ws-arch-card">
                <div class="ws-arch-head">
                  <span>Supported SQL Database Engines</span>
                  <span class="ws-arch-stat tabular-nums">Active: {esc_html(db['engine'].upper())}</span>
                </div>
                <div class="ws-db-grid">
                  <div class="ws-db-tile">{d_sqlite}<div><strong>SQLite</strong><span>WAL + 64MB Cache</span></div></div>
                  <div class="ws-db-tile">{d_mysql}<div><strong>MySQL</strong><span>InnoDB Dialect</span></div></div>
                  <div class="ws-db-tile">{d_maria}<div><strong>MariaDB</strong><span>Native Connector</span></div></div>
                  <div class="ws-db-tile">{d_pg}<div><strong>PostgreSQL</strong><span>Enterprise SQL</span></div></div>
                  <div class="ws-db-tile">{d_mssql}<div><strong>SQL Server</strong><span>TDS / ODBC</span></div></div>
                  <div class="ws-db-tile">{d_oracle}<div><strong>Oracle DB</strong><span>Enterprise Driver</span></div></div>
                </div>
              </div>
            </div>
          </div>

          <!-- Slide 5: BaaS API, Security Shield & Rocket Engine -->
          <div class="ws-slide" data-slide-panel="4">
            <div class="ws-slide-info">
              <div class="ws-slide-meta">{ic_shield}<span>Web Applications · Headless BaaS · Rocket Engine</span></div>
              <h3>Web Applications, BaaS APIs &amp; Sub-1ms Speed</h3>
              <p>Power high-speed web applications, custom BaaS data models, and multi-tenant SaaS backends protected by real-time WAF rules, OTA updates, and Rocket micro-caching.</p>
              <ul class="ws-slide-list">
                <li>{ic_check}<span>Instant CRUD endpoints for web apps &amp; SaaS (<code>/ws-json/app/v1/*</code>)</span></li>
                <li>{ic_check}<span>Real-time SQLi, XSS &amp; traversal WAF protection + 5-tier RBAC</span></li>
                <li>{ic_check}<span>Dynamic GZIP compression, ETag 304 &amp; Sub-1ms In-Memory Cache</span></li>
                <li>{ic_check}<span>Built-in GitHub OTA Update Center inside Admin Settings</span></li>
              </ul>
              <div class="ws-slide-actions">
                <a href="/ws-admin/baas-models" class="ws-fw-btn-primary ws-fw-btn-sm">Open BaaS Studio →</a>
                <a href="/ws-admin/security" class="ws-fw-btn-outline ws-fw-btn-sm">WAF &amp; Security</a>
              </div>
            </div>
            <div class="ws-slide-visual">
              <div class="ws-arch-card">
                <div class="ws-arch-head">
                  <span>API, Security &amp; Rocket Performance Stack</span>
                  <span class="ws-arch-stat tabular-nums">{len(cols)} BaaS Models</span>
                </div>
                <div class="ws-arch-grid-2">
                  <div class="ws-arch-tile">
                    <div class="ws-arch-tile-ic">{ic_activity}</div>
                    <strong>Rocket Micro-Cache</strong>
                    <span>Sub-1ms guest delivery + GZIP</span>
                  </div>
                  <div class="ws-arch-tile">
                    <div class="ws-arch-tile-ic">{ic_key}</div>
                    <strong>Scoped API Keys</strong>
                    <span>Bearer tokens &amp; BaaS CRUD</span>
                  </div>
                  <div class="ws-arch-tile">
                    <div class="ws-arch-tile-ic">{ic_shield}</div>
                    <strong>WAF Shield</strong>
                    <span>SQLi, XSS &amp; IP defense rules</span>
                  </div>
                  <div class="ws-arch-tile">
                    <div class="ws-arch-tile-ic">{ic_server}</div>
                    <strong>Cloudflare Tunnel</strong>
                    <span>Instant public HTTPS edge</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 3. Compact 8-Capability Platform Matrix -->
    <section id="framework-pillars" class="ws-fw-section alignwide" style="border-bottom:none;padding-bottom:2rem;">
      <div class="ws-fw-sec-head">
        <div>
          <p class="ws-fw-kicker">Architecture Matrix</p>
          <h2 class="ws-fw-sec-title">Engineered for Web Applications, SaaS &amp; Modern Software</h2>
          <p class="ws-fw-sec-sub">Eight modular subsystems powering fast web applications, SaaS platforms, enterprise APIs, and publishing.</p>
        </div>
        <div class="ws-fw-filter-bar" role="tablist" aria-label="Filter Platform Pillars">
          <button type="button" class="ws-fw-filter-btn is-active" data-fw-filter="all">All (8)</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="cms">CMS &amp; Design</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="studio">Studio &amp; BaaS</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="data">6 SQL Engines</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="host">Hosting</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="ops">Security &amp; OS</button>
        </div>
      </div>

      <div class="ws-fw-bento-grid" id="wsFwBentoGrid">
        <article class="ws-fw-bento-card" data-fw-cat="cms">
          <div class="ws-fw-card-top">
            <div class="ws-fw-card-id">
              <span class="ws-fw-icon-box">{ic_post}</span>
              <span class="ws-fw-num tabular-nums">01</span>
            </div>
            <span class="ws-fw-tag">Publishing Core</span>
          </div>
          <h3>Editorial CMS &amp; WXR</h3>
          <p>Author with block and HTML workflows, categories, tags, post revisions, and WordPress WXR XML import/export.</p>
          <div class="ws-fw-card-foot">
            <code>/ws-admin/edit</code>
            <a href="/ws-admin/post-new">Write Post →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="cms">
          <div class="ws-fw-card-top">
            <div class="ws-fw-card-id">
              <span class="ws-fw-icon-box">{ic_palette}</span>
              <span class="ws-fw-num tabular-nums">02</span>
            </div>
            <span class="ws-fw-tag">Design &amp; Bridge</span>
          </div>
          <h3>Dual Themes &amp; Hooks</h3>
          <p>Render FSE Block Themes (<code>theme.json</code>) and Classic PHP themes natively with WordPress actions, filters &amp; shortcodes.</p>
          <div class="ws-fw-card-foot">
            <code>theme.json + PHP</code>
            <a href="/ws-admin/site-editor">Site Editor →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="data">
          <div class="ws-fw-card-top">
            <div class="ws-fw-card-id">
              <span class="ws-fw-icon-box">{ic_db}</span>
              <span class="ws-fw-num tabular-nums">03</span>
            </div>
            <span class="ws-fw-tag">Data Layer</span>
          </div>
          <h3>6-Engine SQL Studio</h3>
          <p>Switch across SQLite WAL, MySQL, MariaDB, PostgreSQL, MSSQL &amp; Oracle with auto-provisioned project DBs.</p>
          <div class="ws-fw-card-foot">
            <code>{esc_html(db['engine'].upper())} · {par['parity_percent']}% Parity</code>
            <a href="/ws-admin/database">SQL Studio →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="studio">
          <div class="ws-fw-card-top">
            <div class="ws-fw-card-id">
              <span class="ws-fw-icon-box">{ic_studio}</span>
              <span class="ws-fw-num tabular-nums">04</span>
            </div>
            <span class="ws-fw-tag">App Runtime</span>
          </div>
          <h3>App Studio &amp; DNS</h3>
          <p>Deploy Laravel, React, Node.js, Python &amp; Android PWA apps to subdomains or root domain with registrar DNS guides.</p>
          <div class="ws-fw-card-foot">
            <code>{len(apps)} Mounted Apps</code>
            <a href="/ws-admin/app-studio">Open Studio →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="studio">
          <div class="ws-fw-card-top">
            <div class="ws-fw-card-id">
              <span class="ws-fw-icon-box">{ic_layers}</span>
              <span class="ws-fw-num tabular-nums">05</span>
            </div>
            <span class="ws-fw-tag">Headless API</span>
          </div>
          <h3>BaaS Models &amp; REST</h3>
          <p>Define custom collections with auto-generated CRUD endpoints (<code>/ws-json/app/v1/*</code>), API keys &amp; webhooks.</p>
          <div class="ws-fw-card-foot">
            <code>{len(cols)} BaaS Models</code>
            <a href="/ws-admin/baas-models">Data Models →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="host">
          <div class="ws-fw-card-top">
            <div class="ws-fw-card-id">
              <span class="ws-fw-icon-box">{ic_folder}</span>
              <span class="ws-fw-num tabular-nums">06</span>
            </div>
            <span class="ws-fw-tag">cPanel Hosting</span>
          </div>
          <h3>public_html &amp; Daemons</h3>
          <p>Folder-isolated hosting with live File Manager, code editor, ZIP archiving, custom domain roots &amp; polyglot runtimes.</p>
          <div class="ws-fw-card-foot">
            <code>{len(pub_proj)} Projects</code>
            <a href="/ws-admin/public-html">File Manager →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="ops">
          <div class="ws-fw-card-top">
            <div class="ws-fw-card-id">
              <span class="ws-fw-icon-box">{ic_box}</span>
              <span class="ws-fw-num tabular-nums">07</span>
            </div>
            <span class="ws-fw-tag">Cross-Platform</span>
          </div>
          <h3>OS &amp; Mobile Builder</h3>
          <p>Package Studio projects into Windows (<code>.exe</code>), macOS (<code>.dmg</code>), Linux (<code>.deb</code>) &amp; Android APK/PWA targets.</p>
          <div class="ws-fw-card-foot">
            <code>5 OS Targets</code>
            <a href="/ws-admin/app-builder">OS Builder →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="ops">
          <div class="ws-fw-card-top">
            <div class="ws-fw-card-id">
              <span class="ws-fw-icon-box">{ic_shield}</span>
              <span class="ws-fw-num tabular-nums">08</span>
            </div>
            <span class="ws-fw-tag">Security &amp; Speed</span>
          </div>
          <h3>WAF, OTA &amp; Tunnel</h3>
          <p>Real-time SQLi/XSS WAF shield, GitHub OTA Updater, Rocket micro-caching, and instant HTTPS via Cloudflare Tunnels.</p>
          <div class="ws-fw-card-foot">
            <code>Rocket Engine Active</code>
            <a href="/ws-admin/security">Security Center →</a>
          </div>
        </article>
      </div>
    </section>
    """

    script_html = """<script>
    (function() {
      // 1. Terminal tab switching
      var termTabs = document.querySelectorAll('.ws-fw-ttab');
      var termCodes = document.querySelectorAll('.ws-fw-term-code');
      var copyBtn = document.getElementById('wsFwCopyBtn');

      termTabs.forEach(function(tab) {
        tab.addEventListener('click', function() {
          var target = tab.getAttribute('data-term');
          termTabs.forEach(function(t) { t.classList.remove('is-active'); });
          tab.classList.add('is-active');
          termCodes.forEach(function(code) {
            code.classList.toggle('is-active', code.getAttribute('data-term-content') === target);
          });
        });
      });

      if (copyBtn) {
        copyBtn.addEventListener('click', function() {
          var activeCode = document.querySelector('.ws-fw-term-code.is-active code');
          if (activeCode) {
            var text = activeCode.innerText || activeCode.textContent;
            try {
              navigator.clipboard.writeText(text).then(function() {
                copyBtn.textContent = 'Copied!';
                setTimeout(function() { copyBtn.textContent = 'Copy'; }, 1800);
              });
            } catch (err) {
              copyBtn.textContent = 'Copied!';
              setTimeout(function() { copyBtn.textContent = 'Copy'; }, 1800);
            }
          }
        });
      }

      // 2. Interactive Framework Facilities Slideshow (Auto-play + Manual Controls)
      var slider = document.getElementById('wsFwSlider');
      var slideTabs = document.querySelectorAll('.ws-stab');
      var slidePanels = document.querySelectorAll('.ws-slide');
      var prevBtn = document.getElementById('wsSlidePrev');
      var nextBtn = document.getElementById('wsSlideNext');
      var toggleBtn = document.getElementById('wsSlideToggle');
      var progressBar = document.getElementById('wsSlideProgressBar');
      var totalSlides = slidePanels.length;
      var currentSlide = 0;
      var isPlaying = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      var autoTimer = null;
      var SLIDE_INTERVAL = 5500;

      function restartProgressAnimation() {
        if (!progressBar) return;
        progressBar.classList.remove('is-running');
        void progressBar.offsetWidth;
        if (isPlaying) {
          progressBar.classList.add('is-running');
        }
      }

      function showSlide(index) {
        if (!totalSlides) return;
        currentSlide = (index + totalSlides) % totalSlides;
        slideTabs.forEach(function(t, i) {
          t.classList.toggle('is-active', i === currentSlide);
        });
        slidePanels.forEach(function(p, i) {
          p.classList.toggle('is-active', i === currentSlide);
        });
        restartProgressAnimation();
      }

      function startAutoPlay() {
        clearInterval(autoTimer);
        if (!isPlaying || !totalSlides) return;
        restartProgressAnimation();
        autoTimer = setInterval(function() {
          showSlide(currentSlide + 1);
        }, SLIDE_INTERVAL);
      }

      slideTabs.forEach(function(tab) {
        tab.addEventListener('click', function() {
          var idx = parseInt(tab.getAttribute('data-slide') || '0', 10);
          showSlide(idx);
          startAutoPlay();
        });
      });

      if (prevBtn) {
        prevBtn.addEventListener('click', function() {
          showSlide(currentSlide - 1);
          startAutoPlay();
        });
      }
      if (nextBtn) {
        nextBtn.addEventListener('click', function() {
          showSlide(currentSlide + 1);
          startAutoPlay();
        });
      }
      if (toggleBtn) {
        toggleBtn.textContent = isPlaying ? 'Pause' : 'Play';
        toggleBtn.addEventListener('click', function() {
          isPlaying = !isPlaying;
          toggleBtn.textContent = isPlaying ? 'Pause' : 'Play';
          if (isPlaying) {
            startAutoPlay();
          } else {
            clearInterval(autoTimer);
            if (progressBar) progressBar.classList.remove('is-running');
          }
        });
      }

      if (slider) {
        slider.addEventListener('mouseenter', function() {
          clearInterval(autoTimer);
          if (progressBar) progressBar.classList.remove('is-running');
        });
        slider.addEventListener('mouseleave', function() {
          if (isPlaying) startAutoPlay();
        });
      }

      if (isPlaying) startAutoPlay();

      // 3. Pillars filter switcher
      var filterBtns = document.querySelectorAll('.ws-fw-filter-btn');
      var bentoCards = document.querySelectorAll('#wsFwBentoGrid .ws-fw-bento-card');
      filterBtns.forEach(function(btn) {
        btn.addEventListener('click', function() {
          var target = btn.getAttribute('data-fw-filter');
          filterBtns.forEach(function(b) { b.classList.remove('is-active'); });
          btn.classList.add('is-active');
          bentoCards.forEach(function(card) {
            var cat = card.getAttribute('data-fw-cat');
            var match = (target === 'all' || target === cat);
            card.style.display = match ? '' : 'none';
            if (match) {
              card.classList.remove('is-entering');
              void card.offsetWidth;
              card.classList.add('is-entering');
            }
          });
        });
      });
    })();
    </script>"""

    return markup + "\n" + script_html


def render_classic_docs_portal(theme_slug: str, site_ctx: dict[str, Any]) -> str:
    """
    Render the Documentation-First & Operations Manual landing display for the
    second default theme (`workshop-classic`). Emphasizes how Workshop works,
    how every admin option operates, and official documentation files (`readme.html`,
    `README.md`, `license.txt`, and API references) while preserving consistent
    titles and tone.
    """
    try:
        db = get_database_stats()
    except Exception:
        db = {"engine": "sqlite", "server_version": "3.x", "storage_size": "1.2 MB", "table_count": 18, "total_rows": 24}

    try:
        par = audit_wordpress_parity()
    except Exception:
        par = {"parity_percent": 100.0, "matched_tables": 12, "total_tables": 12}

    try:
        apps = list_mounted_apps()
    except Exception:
        apps = []

    try:
        cols = list_collections()
    except Exception:
        cols = []

    try:
        pub_proj = list_public_html_projects()
    except Exception:
        pub_proj = []

    drv_count = len(SUPPORTED_DATABASES)

    ic_book = ui_icon("page", 17, "#b45309")
    ic_check = ui_icon("check", 15, "#b45309")
    ic_download = ui_icon("download", 15, "currentColor")
    ic_globe = ui_icon("globe", 15, "#b45309")
    ic_layers = ui_icon("layers", 15, "#b45309")
    ic_code = ui_icon("code", 15, "#b45309")
    ic_box = ui_icon("box", 15, "#b45309")
    ic_terminal = ui_icon("terminal", 17, "#b45309")
    ic_sliders = ui_icon("sliders", 17, "#b45309")
    ic_folder = ui_icon("folder-open", 17, "#b45309")
    ic_db = ui_icon("database", 17, "#b45309")
    ic_shield = ui_icon("shield", 17, "#b45309")
    ic_studio = ui_icon("studio", 17, "#b45309")
    ic_post = ui_icon("post", 17, "#b45309")
    ic_palette = ui_icon("palette", 17, "#b45309")
    ic_plugin = ui_icon("plugin", 17, "#b45309")
    ic_key = ui_icon("key", 17, "#b45309")
    ic_server = ui_icon("server", 17, "#b45309")
    ic_search = ui_icon("search", 15, "#64748b")
    ic_ext = ui_icon("external", 14, "currentColor")

    markup = f"""
    <!-- Editorial Documentation Masthead -->
    <section id="wc-overview" class="wc-masthead">
      <div class="wc-masthead-inner">
        <div class="wc-masthead-top">
          <div class="wc-masthead-copy">
            <p class="wc-kicker">High-Speed Python Core · Web Applications, SaaS &amp; Full-Stack · Documentation &amp; Operations Guide · v{esc_html(ws_config.WS_VERSION)}</p>
            <h1 class="wc-headline">High-Speed Framework for Web Applications, SaaS &amp; Modern Software.</h1>
            <p class="wc-lead">
              Built for rapid software development — read the complete documentation and operational manual on how Workshop works, how every control panel option behaves, and how to deploy web applications, SaaS platforms, REST APIs, and isolated <code>public_html</code> projects across {drv_count} SQL engines.
            </p>
            <div class="wc-scope-strip" aria-label="Supported Software Types">
              <span>{ic_globe} Web Applications</span>
              <span>{ic_layers} SaaS Platforms</span>
              <span>{ic_code} REST &amp; BaaS APIs</span>
              <span>{ic_box} Desktop &amp; Android</span>
            </div>
            <div class="wc-masthead-actions">
              <a href="/ws-admin/" class="ws-fw-btn-primary">Launch Control Panel →</a>
              <a href="https://github.com/biswakosh/Workshop" target="_blank" rel="noopener noreferrer" class="ws-fw-btn-outline" style="gap:7px;">{ic_download} Download on GitHub</a>
              <a href="/readme.html" target="_blank" class="ws-fw-btn-outline" style="gap:7px;">{ic_book} Read Full ReadMe</a>
            </div>
          </div>

          <aside class="wc-doc-summary-card" aria-label="Documentation Reference Summary">
            <div class="wc-doc-summary-head">
              {ic_book}
              <div>
                <strong>Official Docs &amp; Runtime Profile</strong>
                <span>Live instance telemetry &amp; quick reference</span>
              </div>
            </div>
            <dl class="wc-doc-dl tabular-nums">
              <div><dt>Active Engine</dt><dd>{esc_html(db.get('engine', 'sqlite').upper())} · {drv_count} SQL Drivers Ready</dd></div>
              <div><dt>Schema Parity</dt><dd>{par['parity_percent']}% ({par['matched_tables']}/{par['total_tables']} Tables)</dd></div>
              <div><dt>Studio Apps</dt><dd>{len(apps)} Active · Multi-Framework</dd></div>
              <div><dt>public_html</dt><dd>{len(pub_proj)} Isolated Workspaces</dd></div>
              <div><dt>BaaS Models</dt><dd>{len(cols)} Custom API Schemas</dd></div>
            </dl>
            <div class="wc-doc-summary-links">
              <a href="/readme.html" target="_blank">readme.html {ic_ext}</a>
              <a href="/ws-admin/docs">A–Z Manual →</a>
              <a href="/license.txt" target="_blank">GPLv2+ License</a>
            </div>
          </aside>
        </div>
      </div>
    </section>

    <!-- Split Developer Documentation & Option Manual Shell -->
    <section class="wc-docs-shell">
      <!-- Sticky Left Table of Contents -->
      <aside class="wc-docs-rail" aria-label="Documentation Navigation">
        <div class="wc-rail-box">
          <label for="wcDocsSearch" class="wc-rail-label">Quick Search Docs &amp; Options</label>
          <div class="wc-rail-search">
            {ic_search}
            <input type="search" id="wcDocsSearch" placeholder="Search option, file, API…" autocomplete="off" />
          </div>
          <div id="wcSearchStatus" class="wc-search-status">10 option guides · 6 chapters</div>

          <nav class="wc-toc" aria-label="Manual Chapters">
            <p class="wc-rail-label" style="margin-top:14px;">Manual Chapters</p>
            <a href="#docs-quickstart" class="wc-toc-link is-active">01. Quick Start &amp; Install</a>
            <a href="#docs-workflow" class="wc-toc-link">02. How Workshop Works</a>
            <a href="#docs-options" class="wc-toc-link">03. Every Option Explained</a>
            <a href="#docs-files" class="wc-toc-link">04. Docs File &amp; Directory Map</a>
            <a href="#docs-api" class="wc-toc-link">05. REST &amp; BaaS API Console</a>
            <a href="#docs-projects" class="wc-toc-link">06. Hosted public_html &amp; Posts</a>
          </nav>

          <div class="wc-rail-docs-files">
            <p class="wc-rail-label">Core Docs Files</p>
            <ul>
              <li><a href="/readme.html" target="_blank"><code>readme.html</code> · Install &amp; Entry Guide</a></li>
              <li><a href="/license.txt" target="_blank"><code>license.txt</code> · GPLv2+ Terms</a></li>
              <li><a href="/ws-admin/docs"><code>/ws-admin/docs</code> · Admin A–Z Docs</a></li>
              <li><a href="https://github.com/biswakosh/Workshop" target="_blank" rel="noopener noreferrer"><code>README.md</code> · GitHub Source</a></li>
            </ul>
          </div>
        </div>
      </aside>

      <!-- Main Documentation Canvas -->
      <div class="wc-docs-main">
        <!-- Chapter 01: Quick Start & 5-Minute Installation -->
        <article id="docs-quickstart" class="wc-chapter">
          <div class="wc-chapter-head">
            <div>
              <p class="wc-chapter-idx">01. Quick Start &amp; 5-Minute Installation</p>
              <h2>Getting Started with Workshop Framework</h2>
            </div>
            <a href="/readme.html" target="_blank" class="ws-fw-btn-outline ws-fw-btn-sm" style="gap:6px;">{ic_book} View readme.html</a>
          </div>
          <p class="wc-chapter-intro">
            Follow the official <code>readme.html</code> and <code>README.md</code> workflow to install Workshop locally, configure any of the 6 SQL database engines, or mount the WSGI server onto production hosting. Choose your setup mode below:
          </p>

          <div class="wc-tab-bar" role="tablist" aria-label="Installation Modes">
            <button type="button" class="wc-tab-btn is-active" data-install-tab="cli">Local CLI Setup</button>
            <button type="button" class="wc-tab-btn" data-install-tab="wizard">Web Installer Wizard</button>
            <button type="button" class="wc-tab-btn" data-install-tab="wsgi">cPanel &amp; WSGI Production</button>
          </div>

          <div class="wc-tab-panel is-active" data-install-panel="cli">
            <ol class="wc-step-list">
              <li><strong>Clone &amp; Enter Repository:</strong> Download the open-source Python codebase from GitHub using Python 3.11+ with zero external pip bottlenecks.</li>
              <li><strong>Initialize Schema &amp; Starter Content:</strong> Run <code>manage.py migrate</code> to build the 12-table WordPress-compatible schema, default themes, and starter records.</li>
              <li><strong>Verify Configuration &amp; Start Server:</strong> Run <code>manage.py check</code> and launch port <code>3000</code> immediately.</li>
            </ol>
            <div class="wc-code-block">
              <div class="wc-code-top">
                <span>bash · 60-Second CLI Quick Start</span>
                <button type="button" class="wc-copy-btn" data-copy-target="wcCliSnippet">Copy Commands</button>
              </div>
              <pre id="wcCliSnippet"><code>git clone https://github.com/biswakosh/Workshop.git
cd Workshop
python3 manage.py migrate
python3 manage.py check
python3 manage.py runserver 0.0.0.0:3000</code></pre>
            </div>
          </div>

          <div class="wc-tab-panel" data-install-panel="wizard">
            <ol class="wc-step-list">
              <li><strong>Choose Database Engine (<code>/ws-admin/setup-config</code>):</strong> Select <strong>SQLite</strong>, <strong>MySQL</strong>, <strong>MariaDB</strong>, <strong>PostgreSQL</strong>, <strong>Microsoft SQL Server</strong>, or <strong>Oracle</strong>. All 6 Python drivers are bundled inside <code>ws_vendor/</code> and ready out of the box.</li>
              <li><strong>Test &amp; Save Config:</strong> Click <em>Test Connection</em> to validate host, port, credentials, and prefix, then save <code>ws-content/db-config.json</code>.</li>
              <li><strong>Run 5-Minute Install (<code>/ws-admin/install</code>):</strong> Enter your Site Title, Admin Username, Password, and Email to finalize installation and open <code>/ws-admin/</code>.</li>
            </ol>
            <div class="wc-inline-links">
              <a href="/ws-admin/setup-config" class="ws-fw-btn-outline ws-fw-btn-sm">Open Database Setup Wizard →</a>
              <a href="/ws-admin/install" class="ws-fw-btn-outline ws-fw-btn-sm">Open Installer Screen</a>
            </div>
          </div>

          <div class="wc-tab-panel" data-install-panel="wsgi">
            <ol class="wc-step-list">
              <li><strong>Point Hosting Entry to <code>passenger_wsgi.py</code>:</strong> Use the built-in cPanel Passenger / Gunicorn / WSGI entry point at the project root.</li>
              <li><strong>Harden Production Secrets:</strong> Update <code>WS_SECRET_KEY</code> in <code>ws_config.py</code>, change the default administrator password in <em>Users → Profile</em>, and connect MySQL/PostgreSQL if scaling.</li>
              <li><strong>Bind Custom Domains:</strong> Map root or subdomains in <em>App Studio</em> or <em>public_html</em> with built-in Cloudflare, Namecheap, GoDaddy, and Route53 DNS instructions.</li>
            </ol>
            <div class="wc-code-block">
              <div class="wc-code-top">
                <span>python · wsgi production entry</span>
                <button type="button" class="wc-copy-btn" data-copy-target="wcWsgiSnippet">Copy Entry</button>
              </div>
              <pre id="wcWsgiSnippet"><code># Point cPanel Python App / Gunicorn to:
from passenger_wsgi import application</code></pre>
            </div>
          </div>
        </article>

        <!-- Chapter 02: How Workshop Works End-to-End -->
        <article id="docs-workflow" class="wc-chapter">
          <div class="wc-chapter-head">
            <div>
              <p class="wc-chapter-idx">02. How Workshop Works</p>
              <h2>End-to-End Operational Workflow</h2>
            </div>
            <a href="/ws-admin/docs" class="ws-fw-btn-outline ws-fw-btn-sm">Open Full Admin Docs →</a>
          </div>
          <p class="wc-chapter-intro">
            Understand how incoming requests flow through Workshop's high-speed Python router, theme engine, app runtime, and multi-engine database layer. Select any stage below to inspect how it operates:
          </p>

          <div class="wc-flow-steps" role="tablist" aria-label="Workshop Workflow Stages">
            <button type="button" class="wc-flow-btn is-active" data-flow-step="0">
              <span>Step 1</span>
              <strong>Request &amp; Route Dispatch</strong>
            </button>
            <button type="button" class="wc-flow-btn" data-flow-step="1">
              <span>Step 2</span>
              <strong>Theme &amp; App Rendering</strong>
            </button>
            <button type="button" class="wc-flow-btn" data-flow-step="2">
              <span>Step 3</span>
              <strong>Project DB &amp; BaaS API</strong>
            </button>
            <button type="button" class="wc-flow-btn" data-flow-step="3">
              <span>Step 4</span>
              <strong>WAF Security &amp; OTA</strong>
            </button>
          </div>

          <div class="wc-flow-detail is-active" data-flow-panel="0">
            <h3>Step 1 — Request Entry, Virtual Hosts &amp; Micro-Cache</h3>
            <p>Every HTTP request enters through <code>workshop/urls.py</code> and <code>ws_index.py</code>. Before hitting the database, the WAF Shield inspects inputs, Virtual Host rules check custom domain bindings, and the in-memory Rocket Micro-Cache (<code>ws_includes/fast_cache.py</code>) serves cached guest pages in under 1ms.</p>
            <div class="wc-flow-meta">
              <span>Core Files: <code>workshop/urls.py</code>, <code>ws_index.py</code>, <code>ws_blog_header.py</code></span>
              <a href="/ws-admin/">Inspect Dashboard →</a>
            </div>
          </div>

          <div class="wc-flow-detail" data-flow-panel="1">
            <h3>Step 2 — Dual Theme Engine &amp; Multi-Framework App Router</h3>
            <p>If a Studio App is mounted to <code>/</code> or a subdomain, <code>ws_compat/framework_bridge.py</code> serves the Laravel, React, Node.js, Python, or Android PWA build directly. Otherwise, <code>ws_compat/theme_engine.py</code> checks the active theme: modern Gutenberg Block Themes (<code>workshop-studio</code> via <code>theme.json</code>) or Classic PHP Templates (<code>workshop-classic</code> via <code>ws_compat/php_bridge.py</code>).</p>
            <div class="wc-flow-meta">
              <span>Core Files: <code>ws_compat/theme_engine.py</code>, <code>ws_compat/php_bridge.py</code></span>
              <a href="/ws-admin/themes">Switch Themes →</a>
            </div>
          </div>

          <div class="wc-flow-detail" data-flow-panel="2">
            <h3>Step 3 — Multi-Engine SQL Dialect &amp; Isolated Project DBs</h3>
            <p><code>ws_includes/db.py</code> and <code>ws_includes/db_dialects.py</code> translate queries transparently across SQLite, MySQL, MariaDB, PostgreSQL, MSSQL, and Oracle. Simultaneously, every project created in App Studio or <code>public_html</code> auto-provisions its own isolated project database manageable inside the browser SQL Studio.</p>
            <div class="wc-flow-meta">
              <span>Core Files: <code>ws_includes/db.py</code>, <code>ws_includes/db_dialects.py</code>, <code>ws_includes/db_manager.py</code></span>
              <a href="/ws-admin/database?tab=projects">Open SQL Studio →</a>
            </div>
          </div>

          <div class="wc-flow-detail" data-flow-panel="3">
            <h3>Step 4 — Background Cron, Security Hardening &amp; GitHub OTA</h3>
            <p>Scheduled publishing, sitemap regeneration, and plugin hooks run via <code>ws_cron.py</code>. Administrators configure firewall rules inside <code>/ws-admin/security</code>, export WXR XML backups in Tools, and fetch verified updates directly from GitHub releases via <code>/ws-admin/settings?tab=updates</code>.</p>
            <div class="wc-flow-meta">
              <span>Core Files: <code>ws_cron.py</code>, <code>ws_admin/includes/class_ws_security.py</code></span>
              <a href="/ws-admin/settings?tab=updates">Check Updates →</a>
            </div>
          </div>
        </article>

        <!-- Chapter 03: Complete Option-by-Option Manual -->
        <article id="docs-options" class="wc-chapter">
          <div class="wc-chapter-head">
            <div>
              <p class="wc-chapter-idx">03. Every Option Explained</p>
              <h2>How Each Control Panel Option Works</h2>
            </div>
            <span class="wc-chapter-count tabular-nums" id="wcOptionCount">10 Options</span>
          </div>
          <p class="wc-chapter-intro">
            Use the category filters or sidebar search to explore what every tool and menu option inside <code>/ws-admin/</code> does and the exact steps to operate it.
          </p>

          <div class="wc-filter-bar" role="group" aria-label="Filter Options by Category">
            <button type="button" class="wc-filter-btn is-active" data-opt-filter="all">All Options</button>
            <button type="button" class="wc-filter-btn" data-opt-filter="cms">Publishing &amp; Themes</button>
            <button type="button" class="wc-filter-btn" data-opt-filter="apps">App Studio &amp; Builds</button>
            <button type="button" class="wc-filter-btn" data-opt-filter="hosting">public_html Hosting</button>
            <button type="button" class="wc-filter-btn" data-opt-filter="data">Database &amp; BaaS</button>
            <button type="button" class="wc-filter-btn" data-opt-filter="ops">Security &amp; Updates</button>
          </div>

          <div class="wc-options-grid" id="wcOptionsGrid">
            <div class="wc-option-card" data-opt-cat="cms" data-search="dashboard overview kpi telemetry activity stream quick draft health">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_sliders}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/</div>
                  <h3>01. Enterprise Activity Dashboard</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Central command screen displaying real-time site KPIs, SVG platform telemetry, Quick Draft editor, and cross-module activity logs.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Sign in at <code>/ws-login</code>, review active DB engine and site health alerts, publish a Quick Draft, or jump into Studio and Public html tabs.</p>
              <a href="/ws-admin/" class="wc-opt-link">Open Dashboard →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="cms" data-search="posts pages media library categories tags wxr xml export import rss">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_post}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/edit · /ws-admin/upload</div>
                  <h3>02. Posts, Pages &amp; Media Library</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Full editorial publishing workflow supporting articles, static pages, taxonomies, revision history, image uploads, and WXR XML portability.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Click <em>Posts → Add New</em> to compose rich HTML or shortcode content, assign categories and featured images, and schedule or publish immediately.</p>
              <a href="/ws-admin/edit" class="wc-opt-link">Manage Posts →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="cms" data-search="themes switcher workshop studio classic documentation site editor customizer menus widgets">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_palette}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/themes · /ws-admin/site-editor</div>
                  <h3>03. Themes, Customizer &amp; Full Site Editor</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Switch between <code>workshop-studio</code> (Showcase) and <code>workshop-classic</code> (Docs Portal), upload WordPress <code>.zip</code> themes, and edit templates visually.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Open <em>Appearance → Themes</em> to preview or activate any theme, use <em>Customize</em> for accent colors and navigation menus, or edit HTML/PHP files directly.</p>
              <a href="/ws-admin/themes" class="wc-opt-link">Open Themes →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="apps" data-search="app studio laravel react vite nodejs python android pwa subdomain custom domain dns">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_studio}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/app-studio</div>
                  <h3>04. App Studio &amp; Subdomain Router</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Scaffolds, runs, and routes Laravel, React + Vite, Node.js, Python, and Android PWA web applications at <code>/apps/&lt;slug&gt;/</code>, subdomains, or root <code>/</code>.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Select a framework template, start the project runtime, and bind custom domains with step-by-step Cloudflare, Namecheap, GoDaddy, or Route53 DNS guides.</p>
              <a href="/ws-admin/app-studio" class="wc-opt-link">Open App Studio →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="hosting" data-search="public_html cpanel file manager zip extract chmod php python node go ruby polyglot runtime">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_folder}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/public-html</div>
                  <h3>05. public_html cPanel &amp; Polyglot Runtime</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Provides isolated multi-folder hosting inside <code>public_html/</code> with an in-browser File Manager, code editor, ZIP archive tools, and multi-language task runner.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Create a folder or upload a <code>.zip</code> bundle, inspect or edit files live, execute PHP/Python/Node/Go scripts under the Runtime tab, and map folder domain roots.</p>
              <a href="/ws-admin/public-html" class="wc-opt-link">Open public_html →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="data" data-search="database studio sqlite mysql mariadb postgresql mssql oracle setup-config sql query dump">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_db}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/database · /ws-admin/setup-config</div>
                  <h3>06. 6-Engine Database &amp; Project SQL Studio</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Connects core Workshop tables to SQLite, MySQL, MariaDB, PostgreSQL, MSSQL, or Oracle, and auto-provisions dedicated SQLite databases for every project.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Switch core engines via <em>Setup Config</em> (all drivers bundled in <code>ws_vendor/</code>), or open the <em>SQL Studio</em> tab to run queries, create tables, and import/export dumps.</p>
              <a href="/ws-admin/database?tab=projects" class="wc-opt-link">Open SQL Studio →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="data" data-search="baas data models headless api keys bearer rest json crud schema">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_key}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/baas-models · /ws-admin/baas-keys</div>
                  <h3>07. BaaS Data Models &amp; Scoped API Keys</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Lets web, SaaS, and mobile apps store structured records via auto-generated REST endpoints at <code>/ws-json/baas/v1/&lt;model&gt;</code>.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Define a custom collection schema in <em>BaaS Models</em>, issue a scoped Bearer token in <em>API Keys</em>, and perform authenticated JSON CRUD requests immediately.</p>
              <a href="/ws-admin/baas-models" class="wc-opt-link">Configure BaaS →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="apps" data-search="desktop android app builder windows macos linux pwa package manifest">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_server}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/app-builder</div>
                  <h3>08. Desktop &amp; Android App Builder</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Compiles and packages web applications into target distribution manifests and wrappers for Windows, macOS, Linux, and Android.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Choose your source Studio app or public URL, set application ID, icon, and permissions, then generate the build package manifest.</p>
              <a href="/ws-admin/app-builder" class="wc-opt-link">Open App Builder →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="cms" data-search="plugins php hooks add_action add_filter shortcodes zip bridge">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_plugin}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/plugins</div>
                  <h3>09. Plugins, Action Hooks &amp; Shortcodes</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Bridges standard WordPress PHP plugins and custom Python extensions into Workshop's <code>add_action</code>, <code>add_filter</code>, and <code>add_shortcode</code> registry.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Activate bundled plugins, upload custom plugin <code>.zip</code> archives, inspect discovered hooks, and embed shortcodes inside any page or post.</p>
              <a href="/ws-admin/plugins" class="wc-opt-link">Manage Plugins →</a>
            </div>

            <div class="wc-option-card" data-opt-cat="ops" data-search="security waf shield cron updates ota github settings health">
              <div class="wc-opt-top">
                <span class="wc-opt-icon">{ic_shield}</span>
                <div>
                  <div class="wc-opt-code">/ws-admin/security · /ws-admin/settings?tab=updates</div>
                  <h3>10. WAF Security, Cron &amp; GitHub OTA Updates</h3>
                </div>
              </div>
              <p class="wc-opt-desc"><strong>What it does:</strong> Protects endpoints with rate limiting &amp; WAF inspection, manages scheduled cron jobs, and checks GitHub releases for 1-click software updates.</p>
              <p class="wc-opt-how"><strong>How to use:</strong> Tune firewall policies under <em>Security</em>, inspect scheduled events in <em>Cron</em>, and verify or apply new platform releases from <em>Settings → Updates</em>.</p>
              <a href="/ws-admin/security" class="wc-opt-link">Security &amp; Updates →</a>
            </div>
          </div>

          <div id="wcOptionsEmpty" class="wc-empty-notice" style="display:none;">
            No options match your search filter. <button type="button" id="wcClearSearchBtn" class="wc-inline-reset">Reset Filter</button>
          </div>
        </article>

        <!-- Chapter 04: Official Docs File & Architecture Map -->
        <article id="docs-files" class="wc-chapter">
          <div class="wc-chapter-head">
            <div>
              <p class="wc-chapter-idx">04. Docs File &amp; Architecture</p>
              <h2>Official Documentation Files &amp; Directory Structure</h2>
            </div>
            <a href="https://github.com/biswakosh/Workshop" target="_blank" rel="noopener noreferrer" class="ws-fw-btn-outline ws-fw-btn-sm" style="gap:6px;">{ic_download} GitHub Repo</a>
          </div>
          <p class="wc-chapter-intro">
            Workshop ships with human-readable documentation right inside the project root and admin console so developers and server administrators always have an offline-ready reference.
          </p>

          <div class="wc-docs-files-grid">
            <div class="wc-file-card">
              <div class="wc-file-head">
                <strong><code>/readme.html</code> — Official ReadMe Guide</strong>
                <a href="/readme.html" target="_blank">Open File ↗</a>
              </div>
              <p>Complete first-run guide covering the 5-Minute Installation steps, core entry URLs (Website, Admin, Studio, public_html, Database Studio, REST API), interface screenshots, and license terms.</p>
            </div>

            <div class="wc-file-card">
              <div class="wc-file-head">
                <strong><code>/ws-admin/docs</code> — Interactive A–Z Admin Manual</strong>
                <a href="/ws-admin/docs">Open Inside Admin →</a>
              </div>
              <p>Searchable in-app documentation portal automatically synchronized with your active database engine, installed plugins, mounted Studio apps, and scheduled cron hooks.</p>
            </div>

            <div class="wc-file-card">
              <div class="wc-file-head">
                <strong><code>README.md</code> — Repository Engineering Spec</strong>
                <a href="https://github.com/biswakosh/Workshop#readme" target="_blank" rel="noopener noreferrer">View on GitHub ↗</a>
              </div>
              <p>Covers platform architecture, capability matrix, App Studio subdomain routing, polyglot runtime commands, REST &amp; BaaS schemas, roadmap, and contribution workflow.</p>
            </div>

            <div class="wc-file-card">
              <div class="wc-file-head">
                <strong><code>/license.txt</code> — GPLv2+ Open-Source License</strong>
                <a href="/license.txt" target="_blank">Read License ↗</a>
              </div>
              <p>Workshop CMS &amp; Framework is free open-source software licensed under the GNU General Public License v2.0 or later, free for personal, agency, and commercial SaaS deployments.</p>
            </div>
          </div>

          <h3 class="wc-subhead">Codebase Directory Structure</h3>
          <div class="wc-table-wrap">
            <table class="wc-dir-table">
              <thead>
                <tr>
                  <th>Path / Module</th>
                  <th>Purpose &amp; Responsibilities</th>
                </tr>
              </thead>
              <tbody>
                <tr data-dir-row="manage.py cli migrate check runserver">
                  <td><code>manage.py</code></td>
                  <td>CLI entry point for database migrations (<code>migrate</code>), health checks (<code>check</code>), and HTTP server startup (<code>runserver 0.0.0.0:3000</code>).</td>
                </tr>
                <tr data-dir-row="passenger_wsgi.py wsgi cpanel hosting">
                  <td><code>passenger_wsgi.py</code></td>
                  <td>Production WSGI adapter compatible with cPanel Python App, Gunicorn, and uWSGI servers.</td>
                </tr>
                <tr data-dir-row="ws_config.py configuration secret prefix database">
                  <td><code>ws_config.py</code></td>
                  <td>Site configuration, security salts, table prefix, active database defaults, and vendored driver path setup.</td>
                </tr>
                <tr data-dir-row="workshop/ server.py urls.py dispatcher router">
                  <td><code>workshop/</code></td>
                  <td>Core HTTP/WSGI dispatcher, static asset handler, REST routing, and virtual-host / subdomain mapper.</td>
                </tr>
                <tr data-dir-row="ws_includes/ db_dialects.py hooks query fast_cache">
                  <td><code>ws_includes/</code></td>
                  <td>6-engine SQL dialect adapter, WordPress <code>WS_Query</code>, hook registry, micro-cache, auth, and REST API controllers.</td>
                </tr>
                <tr data-dir-row="ws_compat/ theme_engine.py php_bridge.py framework_bridge">
                  <td><code>ws_compat/</code></td>
                  <td>FSE Block &amp; Classic PHP theme engine, PHP plugin bridge, App Studio manager, and <code>public_html</code> polyglot runtime.</td>
                </tr>
                <tr data-dir-row="ws_admin/ control panel setup-config install docs">
                  <td><code>ws_admin/</code></td>
                  <td>Modular Admin UI: Dashboard, Posts, Themes, App Studio, public_html cPanel, Database Studio, WAF Security, and Docs.</td>
                </tr>
                <tr data-dir-row="public_html/ isolated projects websites">
                  <td><code>public_html/</code></td>
                  <td>Isolated folder web root where each directory runs as an independent site or polyglot backend service.</td>
                </tr>
                <tr data-dir-row="ws-content/ themes plugins uploads sqlite database">
                  <td><code>ws-content/</code></td>
                  <td>Persistent content directory holding active themes, plugins, media uploads, DB profiles, and local SQLite data.</td>
                </tr>
                <tr data-dir-row="ws_vendor/ bundled database drivers pymysql pg8000 pytds oracledb">
                  <td><code>ws_vendor/</code></td>
                  <td>Self-contained Python database drivers (<code>pymysql</code>, <code>pg8000</code>, <code>pytds</code>, <code>oracledb</code>) ready without external <code>pip</code>.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </article>

        <!-- Chapter 05: REST & Headless BaaS API Live Console -->
        <article id="docs-api" class="wc-chapter">
          <div class="wc-chapter-head">
            <div>
              <p class="wc-chapter-idx">05. REST &amp; Headless BaaS API</p>
              <h2>API Reference &amp; Live Endpoint Tester</h2>
            </div>
            <a href="/ws-json/ws/v2/" target="_blank" class="ws-fw-btn-outline ws-fw-btn-sm">API Index ↗</a>
          </div>
          <p class="wc-chapter-intro">
            Query articles, pages, taxonomies, or custom BaaS models from React, mobile apps, or external services. Test live JSON responses directly below:
          </p>

          <div class="wc-table-wrap" style="margin-bottom:18px;">
            <table class="wc-dir-table">
              <thead>
                <tr>
                  <th>Method &amp; Endpoint</th>
                  <th>Description</th>
                </tr>
              </thead>
              <tbody>
                <tr data-dir-row="get /ws-json/ws/v2/posts articles wordpress">
                  <td><code>GET /ws-json/ws/v2/posts</code></td>
                  <td>Fetch published posts &amp; articles (also mirrored at <code>/wp-json/wp/v2/posts</code>).</td>
                </tr>
                <tr data-dir-row="get /ws-json/ws/v2/pages static pages">
                  <td><code>GET /ws-json/ws/v2/pages</code></td>
                  <td>Retrieve static documentation or landing pages.</td>
                </tr>
                <tr data-dir-row="get /ws-json/ws/v2/categories taxonomy">
                  <td><code>GET /ws-json/ws/v2/categories</code></td>
                  <td>List content categories and item counts.</td>
                </tr>
                <tr data-dir-row="get /ws-json/ws/v2/themes active">
                  <td><code>GET /ws-json/ws/v2/themes</code></td>
                  <td>Inspect installed themes and currently active stylesheet.</td>
                </tr>
                <tr data-dir-row="get post /ws-json/baas/v1/ headless models">
                  <td><code>GET · POST /ws-json/baas/v1/&lt;model&gt;</code></td>
                  <td>Dynamic CRUD endpoints for custom BaaS collections using scoped Bearer API keys.</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="wc-api-console">
            <div class="wc-api-bar">
              <label for="wcApiSelect" class="wc-api-label">Live GET Request</label>
              <select id="wcApiSelect" class="wc-api-select">
                <option value="/ws-json/ws/v2/posts">/ws-json/ws/v2/posts</option>
                <option value="/ws-json/ws/v2/pages">/ws-json/ws/v2/pages</option>
                <option value="/ws-json/ws/v2/categories">/ws-json/ws/v2/categories</option>
                <option value="/ws-json/ws/v2/themes">/ws-json/ws/v2/themes</option>
                <option value="/ws-json/ws/v2/">/ws-json/ws/v2/</option>
              </select>
              <button type="button" id="wcApiRunBtn" class="ws-fw-btn-primary ws-fw-btn-sm">Send GET Request →</button>
            </div>
            <pre id="wcApiOutput" class="wc-api-output">Select an endpoint above and click "Send GET Request →" to inspect live JSON from this Workshop instance.</pre>
          </div>
        </article>
      </div>
    </section>
    <div id="docs-projects"></div>
    """

    script_html = """
    <script>
    (function() {
      // 1. Installation Mode Tabs
      var installBtns = document.querySelectorAll('[data-install-tab]');
      var installPanels = document.querySelectorAll('[data-install-panel]');
      installBtns.forEach(function(btn) {
        btn.addEventListener('click', function() {
          var key = btn.getAttribute('data-install-tab');
          installBtns.forEach(function(b) { b.classList.remove('is-active'); });
          installPanels.forEach(function(p) {
            p.classList.toggle('is-active', p.getAttribute('data-install-panel') === key);
          });
          btn.classList.add('is-active');
        });
      });

      // 2. Copy Code Snippets
      document.querySelectorAll('.wc-copy-btn').forEach(function(btn) {
        btn.addEventListener('click', function() {
          var targetId = btn.getAttribute('data-copy-target');
          var el = targetId ? document.getElementById(targetId) : null;
          if (!el) return;
          var txt = el.textContent || '';
          var orig = btn.textContent;
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(txt).catch(function() {});
          }
          btn.textContent = 'Copied!';
          setTimeout(function() { btn.textContent = orig; }, 1600);
        });
      });

      // 3. How Workshop Works Stepper
      var flowBtns = document.querySelectorAll('[data-flow-step]');
      var flowPanels = document.querySelectorAll('[data-flow-panel]');
      flowBtns.forEach(function(btn) {
        btn.addEventListener('click', function() {
          var idx = btn.getAttribute('data-flow-step');
          flowBtns.forEach(function(b) { b.classList.remove('is-active'); });
          flowPanels.forEach(function(p) {
            p.classList.toggle('is-active', p.getAttribute('data-flow-panel') === idx);
          });
          btn.classList.add('is-active');
        });
      });

      // 4. Options Filter Tabs + Live Sidebar Docs Search
      var activeCat = 'all';
      var optFilterBtns = document.querySelectorAll('[data-opt-filter]');
      var optCards = document.querySelectorAll('#wcOptionsGrid .wc-option-card');
      var searchInput = document.getElementById('wcDocsSearch');
      var searchStatus = document.getElementById('wcSearchStatus');
      var optCountEl = document.getElementById('wcOptionCount');
      var emptyEl = document.getElementById('wcOptionsEmpty');
      var clearBtn = document.getElementById('wcClearSearchBtn');

      function applyOptionFilters() {
        var q = searchInput ? (searchInput.value || '').trim().toLowerCase() : '';
        var visible = 0;
        optCards.forEach(function(card) {
          var cat = card.getAttribute('data-opt-cat') || '';
          var hay = ((card.getAttribute('data-search') || '') + ' ' + (card.textContent || '')).toLowerCase();
          var catMatch = (activeCat === 'all' || cat === activeCat);
          var textMatch = (!q || hay.indexOf(q) !== -1);
          var show = catMatch && textMatch;
          card.style.display = show ? '' : 'none';
          if (show) visible += 1;
        });
        if (optCountEl) optCountEl.textContent = visible + (visible === 1 ? ' Option' : ' Options');
        if (searchStatus) {
          searchStatus.textContent = q
            ? (visible + ' matching option guide' + (visible === 1 ? '' : 's'))
            : '10 option guides · 6 chapters';
        }
        if (emptyEl) emptyEl.style.display = visible === 0 ? '' : 'none';
      }

      optFilterBtns.forEach(function(btn) {
        btn.addEventListener('click', function() {
          activeCat = btn.getAttribute('data-opt-filter') || 'all';
          optFilterBtns.forEach(function(b) { b.classList.remove('is-active'); });
          btn.classList.add('is-active');
          applyOptionFilters();
        });
      });

      if (searchInput) {
        searchInput.addEventListener('input', function() {
          applyOptionFilters();
        });
      }

      if (clearBtn) {
        clearBtn.addEventListener('click', function() {
          activeCat = 'all';
          if (searchInput) searchInput.value = '';
          optFilterBtns.forEach(function(b) {
            b.classList.toggle('is-active', b.getAttribute('data-opt-filter') === 'all');
          });
          applyOptionFilters();
        });
      }

      // 5. Sticky TOC Active Link Highlight
      var tocLinks = document.querySelectorAll('.wc-toc-link');
      tocLinks.forEach(function(link) {
        link.addEventListener('click', function() {
          tocLinks.forEach(function(l) { l.classList.remove('is-active'); });
          link.classList.add('is-active');
        });
      });

      // 6. Live REST Endpoint Tester
      var apiSelect = document.getElementById('wcApiSelect');
      var apiBtn = document.getElementById('wcApiRunBtn');
      var apiOut = document.getElementById('wcApiOutput');
      if (apiBtn && apiSelect && apiOut) {
        apiBtn.addEventListener('click', function() {
          var endpoint = apiSelect.value || '/ws-json/ws/v2/posts';
          apiOut.textContent = 'Fetching GET ' + endpoint + ' ...';
          fetch(endpoint, { headers: { 'Accept': 'application/json' } })
            .then(function(res) {
              return res.text().then(function(txt) {
                try {
                  var parsed = JSON.parse(txt);
                  apiOut.textContent = 'HTTP ' + res.status + ' · GET ' + endpoint + '\\n\\n' + JSON.stringify(parsed, null, 2).slice(0, 2400);
                } catch (e) {
                  apiOut.textContent = 'HTTP ' + res.status + ' · GET ' + endpoint + '\\n\\n' + txt.slice(0, 1200);
                }
              });
            })
            .catch(function(err) {
              apiOut.textContent = 'Request failed: ' + err;
            });
        });
      }
    })();
    </script>
    """
    return markup + "\n" + script_html



def _themes_root() -> Path:
    ws_config.WS_THEMES_DIR.mkdir(parents=True, exist_ok=True)
    return ws_config.WS_THEMES_DIR


def list_themes() -> list[dict[str, Any]]:
    active_slug = get_option("stylesheet", ws_config.WS_DEFAULT_THEME)
    themes: list[dict[str, Any]] = []
    root = _themes_root()

    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir():
            continue
        style_css = entry / "style.css"
        theme_json = entry / "theme.json"
        if not style_css.exists() and not theme_json.exists() and not (entry / "index.php").exists():
            continue
        has_templates = (entry / "templates").is_dir() or (entry / "index.php").exists() or (entry / "template.py").exists()
        if not has_templates:
            continue

        meta = parse_theme_headers(style_css) if style_css.exists() else {}
        if (entry / "template.py").exists():
            engine_type = "Workshop Native"
        elif theme_json.exists() and (entry / "templates").is_dir():
            engine_type = "Block Theme (FSE)"
        else:
            engine_type = "Classic PHP Theme"

        screenshot = ""
        for ext in ("png", "jpg", "jpeg", "webp"):
            if (entry / f"screenshot.{ext}").exists():
                screenshot = f"/ws-content/themes/{entry.name}/screenshot.{ext}"
                break

        styles_dir = entry / "styles"
        variations = []
        if styles_dir.is_dir():
            for sf in sorted(styles_dir.glob("*.json")):
                variations.append(sf.stem)

        themes.append(
            {
                "slug": entry.name,
                "name": meta.get("name") or entry.name.replace("-", " ").title(),
                "version": meta.get("version", "1.0.0"),
                "author": meta.get("author", "Workshop Community"),
                "description": meta.get("description", ""),
                "tags": meta.get("tags", ""),
                "engine": engine_type,
                "active": entry.name == active_slug,
                "screenshot": screenshot,
                "variations": variations,
            }
        )
    return themes


def get_theme_fonts(theme_slug: str) -> list[dict[str, Any]]:
    """Inspect font families declared in theme.json or stored in ws-content/fonts."""
    theme_dir = _themes_root() / theme_slug
    fonts: list[dict[str, Any]] = []
    tj = theme_dir / "theme.json"
    if tj.exists():
        try:
            data = json.loads(tj.read_text(encoding="utf-8", errors="ignore"))
            for ff in data.get("settings", {}).get("typography", {}).get("fontFamilies", []):
                fonts.append(
                    {
                        "name": ff.get("name", ff.get("slug", "Font")),
                        "slug": ff.get("slug", ""),
                        "fontFamily": ff.get("fontFamily", ""),
                        "faces": len(ff.get("fontFace", [])),
                        "source": f"Theme ({theme_slug})",
                    }
                )
        except Exception:
            pass
    custom_fonts_dir = ws_config.WS_CONTENT_DIR / "fonts"
    if custom_fonts_dir.is_dir():
        for fpath in sorted(custom_fonts_dir.iterdir()):
            if fpath.suffix.lower() in (".woff2", ".woff", ".ttf", ".otf"):
                fonts.append(
                    {
                        "name": fpath.stem.replace("-", " ").title(),
                        "slug": fpath.stem,
                        "fontFamily": f"'{fpath.stem}', sans-serif",
                        "faces": 1,
                        "source": f"Uploaded ({fpath.name})",
                    }
                )
    return fonts


def install_theme_zip(raw_bytes: bytes) -> tuple[bool, str]:
    """Extract and validate an uploaded WordPress or Workshop theme .zip package."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile:
        return False, "Invalid ZIP archive."

    names = [n for n in zf.namelist() if not n.startswith("__MACOSX")]
    if not names:
        return False, "ZIP archive is empty."

    top_dirs = {n.split("/")[0] for n in names if "/" in n}
    if len(top_dirs) != 1:
        return False, "Theme ZIP must contain a single top-level theme folder."

    slug = re.sub(r"[^a-zA-Z0-9_-]", "", next(iter(top_dirs)))
    if not slug:
        return False, "Invalid theme folder name."

    has_style = any(n.endswith("style.css") or n.endswith("theme.json") for n in names)
    if not has_style:
        return False, "No style.css or theme.json found inside theme archive."

    dest = _themes_root() / slug
    if dest.exists():
        shutil.rmtree(dest)

    for info in zf.infolist():
        if info.filename.startswith("__MACOSX") or info.is_dir():
            continue
        rel = Path(info.filename)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        target = _themes_root() / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(target, "wb") as out:
            shutil.copyfileobj(src, out)

    return True, f"Theme '{slug}' installed successfully and is ready to activate."


def delete_theme(slug: str) -> tuple[bool, str]:
    """Delete an installed theme directory if it is not the active theme."""
    cleaned = str(slug or "").strip()
    if not cleaned or not re.fullmatch(r"[a-zA-Z0-9_-]+", cleaned):
        return False, "Invalid theme slug."

    active_slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    if cleaned == active_slug:
        return False, f"Cannot delete active theme '{cleaned}'. Activate another theme first."

    root = _themes_root().resolve()
    target = (root / cleaned).resolve()
    if target.parent != root or not target.is_dir():
        return False, f"Theme '{cleaned}' was not found."

    shutil.rmtree(target)
    return True, f"Theme '{cleaned}' deleted permanently."


def _compile_theme_json_css(theme_dir: Path, theme_slug: str) -> str:
    """Compile WordPress theme.json (+ optional variation + custom background/fonts) into CSS."""
    tj_path = theme_dir / "theme.json"
    data: dict[str, Any] = {}
    if tj_path.exists():
        try:
            data = json.loads(tj_path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            data = {}

    variation = get_option("ws_theme_variation", "default")
    if variation and variation != "default":
        var_file = theme_dir / "styles" / f"{variation}.json"
        if not var_file.exists():
            var_file = theme_dir / "styles" / "colors" / f"{variation}.json"
        if var_file.exists():
            try:
                vdata = json.loads(var_file.read_text(encoding="utf-8", errors="ignore"))
                if "settings" in vdata:
                    data.setdefault("settings", {}).update(vdata["settings"])
                if "styles" in vdata:
                    data.setdefault("styles", {}).update(vdata["styles"])
            except Exception:
                pass

    settings = data.get("settings", {})
    styles = data.get("styles", {})
    css_vars: list[str] = []
    font_faces: list[str] = []

    for c in settings.get("color", {}).get("palette", []):
        slug = c.get("slug")
        val = c.get("color")
        if slug and val:
            css_vars.append(f"--wp--preset--color--{slug}: {val};")

    for s in settings.get("spacing", {}).get("spacingSizes", []):
        slug = s.get("slug")
        val = s.get("size")
        if slug and val:
            css_vars.append(f"--wp--preset--spacing--{slug}: {val};")

    for fs in settings.get("typography", {}).get("fontSizes", []):
        slug = fs.get("slug")
        val = fs.get("size")
        if slug and val:
            css_vars.append(f"--wp--preset--font-size--{slug}: {val};")

    for ff in settings.get("typography", {}).get("fontFamilies", []):
        slug = ff.get("slug")
        fam = ff.get("fontFamily")
        if slug and fam:
            css_vars.append(f"--wp--preset--font-family--{slug}: {fam};")
        for face in ff.get("fontFace", []):
            srcs = face.get("src", [])
            if isinstance(srcs, str):
                srcs = [srcs]
            urls = []
            for src in srcs:
                resolved = src.replace("file:.", f"/ws-content/themes/{theme_slug}")
                urls.append(f"url('{resolved}') format('woff2')")
            if urls:
                font_faces.append(
                    f"""@font-face {{
                        font-family: '{face.get("fontFamily", slug)}';
                        font-weight: {face.get("fontWeight", "400")};
                        font-style: {face.get("fontStyle", "normal")};
                        font-display: swap;
                        src: {', '.join(urls)};
                    }}"""
                )

    layout = settings.get("layout", {})
    content_size = layout.get("contentSize", "720px")
    wide_size = layout.get("wideSize", "1240px")
    accent = get_option("ws_custom_accent", "#b45309")
    custom_bg = str(get_option("ws_custom_background_color", "")).strip()
    custom_bg_img = str(get_option("ws_custom_background_image", "")).strip()

    bg_color = custom_bg or styles.get("color", {}).get("background", "#ffffff")
    if isinstance(bg_color, str) and bg_color.startswith("var:preset|color|"):
        bg_color = f"var(--wp--preset--color--{bg_color.split('|')[-1]})"
    text_color = styles.get("color", {}).get("text", "#111827")
    if isinstance(text_color, str) and text_color.startswith("var:preset|color|"):
        text_color = f"var(--wp--preset--color--{text_color.split('|')[-1]})"

    body_font = styles.get("typography", {}).get("fontFamily", "'DM Sans', system-ui, -apple-system, sans-serif")
    if isinstance(body_font, str) and body_font.startswith("var:preset|font-family|"):
        body_font = f"var(--wp--preset--font-family--{body_font.split('|')[-1]})"

    bg_img_rule = f"background-image: url('{esc_url(custom_bg_img)}'); background-size: cover; background-attachment: fixed;" if custom_bg_img else ""

    return "\n".join(font_faces) + f"""
    :root {{
        --wp--style--global--content-size: {content_size};
        --wp--style--global--wide-size: {wide_size};
        --ws-accent: {accent};
        --ws-surface: #ffffff;
        --ws-surface-alt: #f8fafc;
        --ws-border: #e2e8f0;
        --ws-ink: #0f172a;
        --ws-muted: #64748b;
        --wp--preset--spacing--10: 0.5rem;
        --wp--preset--spacing--20: 0.75rem;
        --wp--preset--spacing--30: 1.25rem;
        --wp--preset--spacing--40: 1.75rem;
        --wp--preset--spacing--50: 2.5rem;
        --wp--preset--spacing--60: 3.5rem;
        --wp--preset--spacing--70: 4.5rem;
        --wp--preset--spacing--80: 6rem;
        --wp--preset--font-size--small: 0.875rem;
        --wp--preset--font-size--medium: 1.05rem;
        --wp--preset--font-size--large: 1.35rem;
        --wp--preset--font-size--x-large: 2rem;
        --wp--preset--font-size--xx-large: 2.75rem;
        {' '.join(css_vars)}
    }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
        margin: 0;
        background: {bg_color};
        {bg_img_rule}
        color: {text_color};
        font-family: {body_font};
        line-height: 1.68;
        font-size: 16px;
        -webkit-font-smoothing: antialiased;
    }}
    a {{ color: inherit; text-decoration-thickness: 1px; text-underline-offset: 0.16em; }}
    a:hover {{ color: var(--ws-accent); }}
    img {{ max-width: 100%; height: auto; display: block; }}
    .wp-site-blocks {{ min-height: 100vh; display: flex; flex-direction: column; }}
    .wp-site-blocks > main, .wp-block-group {{ max-width: 100%; }}
    .wp-block-group, .wp-block-post-content {{ width: 100%; }}
    main.wp-block-group {{ flex: 1; padding: 0 24px; }}
    main.wp-block-group > *, .alignwide {{ max-width: var(--wp--style--global--wide-size); margin-left: auto; margin-right: auto; }}
    .wp-block-group > p, .wp-block-post-content > p, .wp-block-post-content > h1, .wp-block-post-content > h2,
    .wp-block-post-content > h3, .wp-block-post-content > blockquote, .wp-block-post-content > ul,
    .wp-block-post-content > ol, .ws-narrow {{
        max-width: var(--wp--style--global--content-size);
        margin-left: auto;
        margin-right: auto;
    }}
    .alignfull {{ max-width: 100%; width: 100%; }}
    .wp-block-group.is-flex, .wp-block-navigation ul {{ display: flex; flex-wrap: wrap; align-items: center; gap: 1.25rem; list-style: none; padding: 0; margin: 0; }}
    .wp-block-site-title {{ margin: 0; font-size: 1.25rem; font-weight: 700; letter-spacing: -0.02em; }}
    .wp-block-site-title a {{ text-decoration: none; }}
    .wp-block-site-tagline {{ margin: 0.25rem 0 0; opacity: 0.72; font-size: 0.92rem; }}
    .wp-block-columns {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 2rem; }}
    .wp-block-buttons {{ display: flex; flex-wrap: wrap; gap: 0.75rem; }}
    .wp-block-button__link {{ display: inline-block; padding: 0.7rem 1.3rem; border-radius: 6px; background: var(--ws-accent); color: #fff; text-decoration: none; font-weight: 600; }}
    .wp-block-post-template {{ list-style: none; padding: 0; margin: 0; display: grid; gap: 3rem; }}
    .wp-block-post-featured-image {{ margin: 0 0 1.25rem; overflow: hidden; border-radius: 6px; }}
    .wp-block-post-featured-image img {{ width: 100%; max-height: 460px; object-fit: cover; }}
    .wp-block-post-title {{ margin: 0 0 0.75rem; font-size: clamp(1.6rem, 2.6vw, 2.35rem); line-height: 1.2; letter-spacing: -0.025em; }}
    .wp-block-post-title a {{ text-decoration: none; }}
    .wp-block-post-date {{ font-size: 0.875rem; opacity: 0.7; display: block; margin-top: 0.75rem; }}
    .wp-block-quote {{ border-left: 3px solid var(--ws-accent); padding: 0.25rem 0 0.25rem 1.25rem; margin: 1.75rem auto; font-style: italic; opacity: 0.9; }}
    .has-small-font-size {{ font-size: var(--wp--preset--font-size--small); }}
    .has-medium-font-size {{ font-size: var(--wp--preset--font-size--medium); }}
    .has-large-font-size {{ font-size: var(--wp--preset--font-size--large); }}
    .has-x-large-font-size {{ font-size: var(--wp--preset--font-size--x-large); }}
    .ws-header-wrap {{ position: sticky; top: 0; z-index: 100; border-bottom: 1px solid rgba(15,23,42,0.08); background: rgba(255,255,255,0.95); backdrop-filter: blur(12px); }}
    .ws-header-inner {{ max-width: var(--wp--style--global--wide-size); margin: 0 auto; padding: 14px 24px; display: flex; align-items: center; justify-content: space-between; gap: 20px; }}
    .ws-brand-wrap {{ display: flex; align-items: center; gap: 12px; }}
    .ws-brand-wordmark, .ws-brand-wrap .wp-block-site-title a {{ font-weight: 800; color: #0f172a; text-decoration: none; white-space: nowrap; }}
    .ws-nav-list {{ display: flex; align-items: center; gap: 28px; list-style: none; margin: 0; padding: 0; }}
    .ws-nav-list a {{ color: #64748b; text-decoration: none; font-weight: 500; font-size: 0.93rem; white-space: nowrap; }}
    .ws-nav-list a:hover {{ color: #0f172a; }}
    .ws-header-actions {{ display: flex; align-items: center; gap: 12px; }}
    .ws-nav-cta {{ display: inline-flex; align-items: center; gap: 6px; padding: 7px 16px; border-radius: 6px; background: #0f172a; color: #fff; font-size: 0.88rem; font-weight: 600; text-decoration: none; white-space: nowrap; }}
    .ws-mobile-toggle {{ display: none; background: transparent; border: 1px solid rgba(15,23,42,0.14); border-radius: 6px; padding: 6px 12px; font-size: 0.88rem; cursor: pointer; }}
    .ws-custom-header-banner {{ max-width: var(--wp--style--global--wide-size); margin: 1.25rem auto 0; padding: 0 24px; }}
    .ws-custom-header-banner img {{ width: 100%; max-height: 260px; object-fit: cover; border-radius: 8px; }}
    .ws-footer-wrap {{ border-top: 1px solid rgba(15,23,42,0.08); margin-top: 4rem; padding: 3rem 24px; }}
    .ws-comments {{ max-width: var(--wp--style--global--content-size); margin: 3rem auto 0; padding-top: 2rem; border-top: 1px solid rgba(15,23,42,0.1); }}
    .ws-comment-item {{ padding: 1rem 0; border-bottom: 1px solid rgba(15,23,42,0.06); }}
    .ws-comment-form input, .ws-comment-form textarea {{ width: 100%; padding: 10px 12px; border: 1px solid rgba(15,23,42,0.18); border-radius: 6px; margin-bottom: 12px; font: inherit; }}
    .ws-comment-form button {{ background: #111827; color: #fff; border: none; padding: 10px 20px; border-radius: 6px; font-weight: 600; cursor: pointer; }}
    .ws-pagination {{ max-width: var(--wp--style--global--wide-size); margin: 2.5rem auto; display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
    .ws-pagination a {{ padding: 8px 14px; border: 1px solid rgba(15,23,42,0.14); border-radius: 6px; text-decoration: none; font-size: 0.9rem; }}
    .ws-admin-bar {{ background: #0f172a; color: #e2e8f0; font-family: 'Plus Jakarta Sans', system-ui, sans-serif; font-size: 13px; padding: 0 18px; height: 36px; display: flex; align-items: center; justify-content: space-between; position: sticky; top: 0; z-index: 9999; }}
    .ws-admin-bar a {{ color: #e2e8f0; text-decoration: none; padding: 4px 10px; border-radius: 4px; }}
    .ws-admin-bar a:hover {{ background: rgba(255,255,255,0.12); color: #fff; }}
    .ws-plugin-badge {{ display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border: 1px solid rgba(15,23,42,0.16); border-radius: 4px; font-size: 0.82rem; font-weight: 600; }}
    """


def _render_navigation_html() -> str:
    items = get_option("ws_nav_menu", [])
    if not isinstance(items, list) or not items:
        items = [{"label": "Home", "url": "/"}, {"label": "About", "url": "/about/"}]
    links = "".join(
        f'<li class="wp-block-navigation-item"><a class="wp-block-navigation-item__content" href="{esc_url(it.get("url", "/"))}">{esc_html(it.get("label", ""))}</a></li>'
        for it in items
    )
    return f'<nav class="wp-block-navigation" aria-label="Main navigation"><ul class="wp-block-navigation__container">{links}</ul></nav>'


def _render_comments_html(post: dict[str, Any]) -> str:
    comments = get_comments_for_post(post["ID"], approved_only=True)
    by_parent: dict[int, list[dict[str, Any]]] = {}
    for c in comments:
        by_parent.setdefault(int(c.get("comment_parent") or 0), []).append(c)

    def _render_thread(parent_id: int, depth: int = 0) -> str:
        html_out = ""
        for c in by_parent.get(parent_id, []):
            margin = min(depth * 24, 72)
            html_out += f"""
            <div class="ws-comment-item" style="margin-left:{margin}px;">
              <div style="font-weight:600;font-size:0.95rem;">{esc_html(c['comment_author'])} <span style="font-weight:400;opacity:0.6;font-size:0.82rem;">· {esc_html(format_date(c['comment_date']))}</span></div>
              <p style="margin:0.4rem 0 0;">{esc_html(c['comment_content'])}</p>
            </div>
            {_render_thread(c["comment_ID"], depth + 1)}
            """
        return html_out

    items_html = _render_thread(0)
    if not items_html:
        items_html = '<p style="opacity:0.65;font-size:0.95rem;">No comments yet. Start the conversation below.</p>'

    return f"""
    <section class="ws-comments" id="comments">
      <h3 style="margin-top:0;">Comments ({len(comments)})</h3>
      {items_html}
      <form class="ws-comment-form" method="post" action="/ws-comments-post" style="margin-top:1.75rem;">
        <input type="hidden" name="comment_post_ID" value="{post['ID']}" />
        <input type="hidden" name="redirect_to" value="{esc_attr(post['permalink'])}" />
        <h4 style="margin:0 0 0.75rem;">Leave a Reply</h4>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
          <input type="text" name="author" placeholder="Your name *" required />
          <input type="email" name="email" placeholder="Email address *" required />
        </div>
        <textarea name="comment" rows="4" placeholder="Write your comment..." required></textarea>
        <button type="submit">Post Comment</button>
      </form>
    </section>
    """


def _render_block_template(
    raw_html: str,
    theme_dir: Path,
    theme_slug: str,
    site_ctx: dict[str, Any],
    query: WS_Query,
    single_post: Optional[dict[str, Any]] = None,
    depth: int = 0,
) -> str:
    if depth > 6 or not raw_html:
        return raw_html

    # 1. Resolve <!-- wp:template-part {"slug":"..."} /-->
    def _tpl_part(m: re.Match) -> str:
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        slug = attrs.get("slug", "")
        part_file = theme_dir / "parts" / f"{slug}.html"
        part_raw = ""
        if part_file.exists():
            part_raw = part_file.read_text(encoding="utf-8", errors="ignore")
        elif slug == "header":
            part_raw = (
                '<div class="ws-header-inner">'
                '<div class="ws-brand-wrap"><!-- wp:site-logo /--><!-- wp:site-title /--></div>'
                '<div class="ws-nav-slot" id="wsNavSlot"><nav aria-label="Primary navigation">'
                '<ul class="ws-nav-list">'
                '<li><a href="/#ws-hero">Overview</a></li>'
                '<li><a href="/#framework-slideshow">Facilities</a></li>'
                '<li><a href="/#framework-pillars">Architecture</a></li>'
                '<li><a href="/readme.html">Docs</a></li>'
                '</ul></nav></div>'
                '<div class="ws-header-actions">'
                '<a class="ws-nav-cta" href="/ws-admin/">Admin Console &rarr;</a>'
                '<button type="button" class="ws-mobile-toggle" id="wsMobileToggle" aria-expanded="false" aria-controls="wsNavSlot">Menu</button>'
                '</div></div>'
            )
        elif slug == "footer":
            part_raw = (
                '<div class="ws-footer-inner"><div class="ws-footer-grid">'
                '<div class="ws-footer-brand">'
                '<div class="ws-brand-wrap" style="margin-bottom:8px;"><!-- wp:site-logo /--><!-- wp:site-title /--></div>'
                '<!-- wp:site-tagline /-->'
                '<p class="ws-footer-copy">High-speed Python framework &amp; CMS engineered for web applications, SaaS platforms, enterprise software &amp; mobile apps, and isolated public_html hosting.</p>'
                '<div class="ws-footer-standards"><a href="/ws-json/ws/v2/posts">REST API v2</a><span>/</span><a href="/readme.html">Docs</a><span>/</span><a href="/license.txt">GPLv2</a><span>/</span><a href="https://github.com/biswakosh/Workshop" target="_blank" rel="noopener noreferrer">GitHub</a></div>'
                '</div>'
                '<div class="ws-footer-col"><h3>Platform</h3><ul>'
                '<li><a href="/#ws-hero">Framework Overview</a></li>'
                '<li><a href="/#framework-slideshow">Facilities Slideshow</a></li>'
                '<li><a href="/#framework-pillars">Architecture Matrix</a></li>'
                '<li><a href="/ws-admin/">Admin Dashboard</a></li>'
                '</ul></div>'
                '<div class="ws-footer-col"><h3>Developer</h3><ul>'
                '<li><a href="/ws-admin/app-studio">App Studio</a></li>'
                '<li><a href="/ws-admin/database">6-Engine SQL Studio</a></li>'
                '<li><a href="/ws-admin/public-html">public_html cPanel</a></li>'
                '<li><a href="/ws-admin/baas-models">BaaS Data Models</a></li>'
                '</ul></div>'
                '<div class="ws-footer-col"><h3>Operations</h3><ul>'
                '<li><a href="/ws-admin/site-editor">Full Site Editor</a></li>'
                '<li><a href="/ws-admin/themes">Theme Directory</a></li>'
                '<li><a href="/ws-admin/security">WAF Security Shield</a></li>'
                '<li><a href="/ws-admin/update-core">OTA System Updates</a></li>'
                '</ul></div>'
                '</div><div class="ws-footer-bottom">'
                '<span>Workshop Framework &amp; CMS · High-Speed Polyglot Platform</span>'
                '<div><a href="https://github.com/biswakosh/Workshop" target="_blank" rel="noopener noreferrer">GitHub</a> · <a href="/readme.html">Documentation</a> · <a href="/ws-admin/">Control Panel</a></div>'
                '</div></div>'
            )
        if not part_raw:
            return ""
        inner = _render_block_template(part_raw, theme_dir, theme_slug, site_ctx, query, single_post, depth + 1)
        if slug == "header":
            hdr_img = str(get_option("ws_custom_header_image", "")).strip()
            banner = f'<div class="ws-custom-header-banner"><img src="{esc_url(hdr_img)}" alt="Header" /></div>' if hdr_img else ""
            return f'<header class="ws-header-wrap">{inner}</header>{banner}'
        if slug == "footer":
            return f'<footer class="ws-footer-wrap">{inner}</footer>'
        return inner

    out = re.sub(r"<!--\s*wp:template-part\s+(\{.*?\})\s*/-->", _tpl_part, raw_html, flags=re.DOTALL)

    # 2. Resolve <!-- wp:pattern {"slug":"..."} /-->
    def _pattern(m: re.Match) -> str:
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        slug = attrs.get("slug", "")
        short_slug = slug.split("/")[-1] if "/" in slug else slug
        pat_php = theme_dir / "patterns" / f"{short_slug}.php"
        pat_html = theme_dir / "patterns" / f"{short_slug}.html"
        if pat_php.exists():
            raw_pat = evaluate_wp_pattern_php(pat_php.read_text(encoding="utf-8", errors="ignore"), theme_slug, site_ctx)
            return _render_block_template(raw_pat, theme_dir, theme_slug, site_ctx, query, single_post, depth + 1)
        if pat_html.exists():
            raw_pat = pat_html.read_text(encoding="utf-8", errors="ignore")
            return _render_block_template(raw_pat, theme_dir, theme_slug, site_ctx, query, single_post, depth + 1)
        return ""

    out = re.sub(r"<!--\s*wp:pattern\s+(\{.*?\})\s*/-->", _pattern, out, flags=re.DOTALL)

    # 3. Resolve <!-- wp:post-template ... --> ... <!-- /wp:post-template -->
    def _post_template(m: re.Match) -> str:
        inner_tpl = m.group(1)
        if not query.posts:
            return ""
        items = []
        for post in query.posts:
            rendered_item = _render_single_post_tokens(inner_tpl, post, site_ctx, preview_mode=True)
            items.append(f'<li class="wp-block-post">{rendered_item}</li>')
        return f'<ul class="wp-block-post-template">{"".join(items)}</ul>'

    out = re.sub(
        r"<!--\s*wp:post-template(?:\s+\{.*?\})?\s*-->(.*?)<!--\s*/wp:post-template\s*-->",
        _post_template,
        out,
        flags=re.DOTALL,
    )

    # 4. Resolve <!-- wp:query-no-results --> ... <!-- /wp:query-no-results -->
    def _no_results(m: re.Match) -> str:
        return m.group(1) if not query.posts else ""

    out = re.sub(
        r"<!--\s*wp:query-no-results\s*-->(.*?)<!--\s*/wp:query-no-results\s*-->",
        _no_results,
        out,
        flags=re.DOTALL,
    )

    # 5. Resolve <!-- wp:query-pagination ... --> ... <!-- /wp:query-pagination -->
    def _pagination(_m: re.Match) -> str:
        if query.max_num_pages <= 1:
            return ""
        prev_link = f'<a href="?paged={query.current_page - 1}">← Previous</a>' if query.current_page > 1 else "<span></span>"
        next_link = f'<a href="?paged={query.current_page + 1}">Next →</a>' if query.current_page < query.max_num_pages else "<span></span>"
        return f'<div class="ws-pagination">{prev_link}<span style="opacity:0.7;font-size:0.9rem;">Page {query.current_page} of {query.max_num_pages}</span>{next_link}</div>'

    out = re.sub(
        r"<!--\s*wp:query-pagination(?:\s+\{.*?\})?\s*(?:/-->|-->.*?<!--\s*/wp:query-pagination\s*-->)",
        _pagination,
        out,
        flags=re.DOTALL,
    )

    # Strip out wrapper comments for wp:query and /wp:query
    out = re.sub(r"<!--\s*/?wp:query(?:\s+\{.*?\})?\s*-->", "", out)

    # 6. Resolve single post/page tokens if present outside post-template
    if single_post:
        out = _render_single_post_tokens(out, single_post, site_ctx, preview_mode=False)

    # 7. Dynamic Widget Blocks (latest-posts, categories, tag-cloud, public-html-projects, framework landing)
    out = re.sub(
        r"<!--\s*wp:workshop-framework-landing(?:\s+\{.*?\})?\s*/-->",
        lambda _m: render_framework_landing_showcase(theme_slug, site_ctx),
        out,
    )
    out = re.sub(
        r"<!--\s*wp:latest-posts(?:\s+\{.*?\})?\s*/-->",
        lambda _m: '<ul class="wp-block-latest-posts">' + "".join(
            f'<li><a href="{esc_url(po["permalink"])}">{esc_html(po["post_title"])}</a></li>'
            for po in WS_Query(post_type="post", posts_per_page=5).posts
        ) + "</ul>",
        out,
    )
    out = re.sub(
        r"<!--\s*wp:public-html-projects(?:\s+\{.*?\})?\s*/-->",
        lambda _m: _render_public_html_showcase_html(),
        out,
    )
    out = re.sub(
        r"<!--\s*wp:categories(?:\s+\{.*?\})?\s*/-->",
        lambda _m: '<ul class="wp-block-categories">' + "".join(
            f'<li><a href="/category/{esc_url(c["slug"])}/">{esc_html(c["name"])}</a> ({c["count"]})</li>'
            for c in get_terms("category")
        ) + "</ul>",
        out,
    )
    out = re.sub(
        r"<!--\s*wp:tag-cloud(?:\s+\{.*?\})?\s*/-->",
        lambda _m: '<div class="wp-block-tag-cloud" style="display:flex;gap:8px;flex-wrap:wrap;">' + "".join(
            f'<a href="/tag/{esc_url(t["slug"])}/">{esc_html(t["name"])}</a>'
            for t in get_terms("post_tag")
        ) + "</div>",
        out,
    )

    # 8. Resolve site-level blocks
    site_title = esc_html(site_ctx.get("site_title", "Workshop"))
    tagline = esc_html(site_ctx.get("tagline", ""))
    logo_url = site_ctx.get("logo_url", "")

    out = re.sub(
        r"<!--\s*wp:site-title(?:\s+\{.*?\})?\s*/-->",
        f'<p class="wp-block-site-title"><a href="/">{site_title}</a></p>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:site-tagline(?:\s+\{.*?\})?\s*/-->",
        f'<p class="wp-block-site-tagline">{tagline}</p>',
        out,
    )
    def _render_site_logo_block() -> str:
        raw_logo = str(logo_url or "").strip()
        resolved_exists = False
        if raw_logo.startswith(("http://", "https://", "data:image/")):
            resolved_exists = True
        elif raw_logo.startswith(("/ws-content/", "/wp-content/")):
            rel = raw_logo.split("/ws-content/", 1)[-1] if "/ws-content/" in raw_logo else raw_logo.split("/wp-content/", 1)[-1]
            cand = (ws_config.WS_CONTENT_DIR / rel).resolve()
            resolved_exists = str(cand).startswith(str(ws_config.WS_CONTENT_DIR.resolve())) and cand.is_file()
        elif raw_logo.startswith(("/ws-admin/", "/assets/", "/public/")):
            rel = raw_logo.lstrip("/")
            resolved_exists = (ws_config.BASE_DIR / rel).is_file() or (ws_config.BASE_DIR / "public" / rel).is_file()
        src = raw_logo if resolved_exists else "/ws-admin/images/workshop-logo.png"
        return f'<a href="/" class="ws-site-logo" aria-label="{site_title} Home"><img src="{esc_url(src)}" alt="{site_title}" /></a>'

    out = re.sub(
        r"<!--\s*wp:site-logo(?:\s+\{.*?\})?\s*/-->",
        lambda _m: _render_site_logo_block(),
        out,
    )
    out = re.sub(
        r"<!--\s*wp:navigation(?:\s+\{.*?\})?\s*(?:/-->|-->.*?<!--\s*/wp:navigation\s*-->)",
        lambda _m: _render_navigation_html(),
        out,
        flags=re.DOTALL,
    )
    out = re.sub(
        r"<!--\s*wp:search(?:\s+\{.*?\})?\s*/-->",
        '<form role="search" method="get" action="/" style="display:flex;gap:8px;max-width:440px;margin:1rem 0;"><input type="search" name="s" placeholder="Search Workshop…" style="flex:1;padding:10px 12px;border:1px solid #cbd5e1;border-radius:6px;" /><button type="submit" style="padding:10px 18px;background:#0f172a;color:#fff;border:none;border-radius:6px;cursor:pointer;">Search</button></form>',
        out,
    )

    return out


def _render_single_post_tokens(html_chunk: str, post: dict[str, Any], site_ctx: dict[str, Any], preview_mode: bool = False) -> str:
    title = esc_html(apply_filters("the_title", post["post_title"]))
    permalink = esc_url(post["permalink"])
    img = post.get("featured_image", "")
    raw_content = post.get("post_content", "")
    rendered_content = do_shortcode(str(apply_filters("the_content", raw_content)))
    excerpt = esc_html(post.get("excerpt_rendered", ""))
    date_str = esc_html(format_date(post.get("post_date", "")))
    author_name = esc_html(post.get("author_name", "Workshop Admin"))

    out = html_chunk
    def _title_repl(m: re.Match) -> str:
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        lvl = int(attrs.get("level", 2 if preview_mode else 1))
        is_link = attrs.get("isLink", preview_mode)
        inner = f'<a href="{permalink}">{title}</a>' if is_link else title
        return f'<h{lvl} class="wp-block-post-title">{inner}</h{lvl}>'

    out = re.sub(r"<!--\s*wp:post-title(?:\s+(\{.*?\}))?\s*/-->", _title_repl, out)

    def _img_repl(m: re.Match) -> str:
        if not img:
            return ""
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        is_link = attrs.get("isLink", preview_mode)
        tag = f'<img src="{esc_url(img)}" alt="{esc_attr(post["post_title"])}" />'
        inner = f'<a href="{permalink}">{tag}</a>' if is_link else tag
        return f'<figure class="wp-block-post-featured-image">{inner}</figure>'

    out = re.sub(r"<!--\s*wp:post-featured-image(?:\s+(\{.*?\}))?\s*/-->", _img_repl, out)

    out = re.sub(
        r"<!--\s*wp:post-content(?:\s+\{.*?\})?\s*/-->",
        lambda _m: f'<div class="wp-block-post-content">{f"<p>{excerpt}</p><p><a href={permalink}>Continue reading →</a></p>" if preview_mode and len(raw_content) > 650 else rendered_content}</div>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:post-excerpt(?:\s+\{.*?\})?\s*/-->",
        f'<div class="wp-block-post-excerpt"><p>{excerpt}</p></div>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:post-date(?:\s+\{.*?\})?\s*/-->",
        f'<time class="wp-block-post-date">{date_str}</time>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:post-author-name(?:\s+\{.*?\})?\s*/-->",
        f'<span class="wp-block-post-author-name">{author_name}</span>',
        out,
    )

    def _terms_repl(m: re.Match) -> str:
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        tax = attrs.get("term", "category")
        terms = post.get("tags", []) if tax == "post_tag" else post.get("categories", [])
        if not terms:
            return ""
        links = " · ".join(
            f'<a href="/{"tag" if tax == "post_tag" else "category"}/{esc_url(t["slug"])}/">{esc_html(t["name"])}</a>'
            for t in terms
        )
        return f'<div class="wp-block-post-terms" style="font-size:0.875rem;opacity:0.75;">{links}</div>'

    out = re.sub(r"<!--\s*wp:post-terms(?:\s+(\{.*?\}))?\s*/-->", _terms_repl, out)
    out = re.sub(
        r"<!--\s*wp:comments(?:\s+\{.*?\})?\s*(?:/-->|-->.*?<!--\s*/wp:comments\s*-->)",
        lambda _m: _render_comments_html(post) if not preview_mode and post.get("comment_status", "open") == "open" else "",
        out,
        flags=re.DOTALL,
    )
    return out


def render_frontend_page(
    view_type: str,
    query: WS_Query,
    current_user: Optional[dict[str, Any]] = None,
    single_post: Optional[dict[str, Any]] = None,
    archive_title: str = "",
    preview_theme: str = "",
) -> str:
    """Render any public frontend view using the active Theme (Native, Block Theme, or Classic PHP Theme)."""
    theme_slug = get_option("stylesheet", ws_config.WS_DEFAULT_THEME)
    if preview_theme and re.fullmatch(r"[a-zA-Z0-9_-]+", preview_theme):
        cand_dir = _themes_root() / preview_theme
        if cand_dir.is_dir():
            theme_slug = preview_theme
    theme_dir = _themes_root() / theme_slug
    if not theme_dir.exists():
        theme_slug = ws_config.WS_DEFAULT_THEME
        theme_dir = _themes_root() / theme_slug

    site_title = str(get_option("blogname", "Workshop"))
    tagline = str(get_option("blogdescription", ""))
    logo_url = str(get_option("ws_site_logo", "/ws-content/uploads/workshop-logo.jpg"))

    page_title = site_title
    if single_post:
        page_title = f"{single_post['post_title']} — {site_title}"
    elif archive_title:
        page_title = f"{archive_title} — {site_title}"

    site_ctx = {
        "site_title": site_title,
        "tagline": tagline,
        "logo_url": logo_url,
        "page_title": page_title,
        "archive_title": archive_title,
    }

    do_action("ws_enqueue_scripts")

    admin_bar = ""
    if current_user:
        edit_link = f'<a href="/ws-admin/post?post={single_post["ID"]}">Edit {single_post["post_type"].title()}</a>' if single_post else ""
        admin_bar = f"""
        <div class="ws-admin-bar">
          <div style="display:flex;align-items:center;gap:8px;">
            <a href="/ws-admin/" style="font-weight:700;">Workshop</a>
            <a href="/ws-admin/">Dashboard</a>
            <a href="/ws-admin/post-new">+ New Post</a>
            {edit_link}
            <a href="/ws-admin/site-editor">Edit Site</a>
            <a href="/ws-admin/themes">Themes</a>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <span style="opacity:0.75;">{esc_html(current_user.get('display_name', 'Admin'))}</span>
            <a href="/ws-login?action=logout">Log Out</a>
          </div>
        </div>
        """

    # Classic PHP Theme path
    if not (theme_dir / "templates").is_dir() and (theme_dir / "index.php").exists():
        tpl_map = {"single": "single.php", "page": "page.php", "archive": "archive.php", "search": "search.php", "404": "404.php"}
        rendered = render_classic_php_theme(
            theme_dir,
            theme_slug,
            tpl_map.get(view_type, "index.php"),
            query.posts,
            site_ctx,
            single_post=single_post,
        )
        if admin_bar and "<body" in rendered:
            rendered = re.sub(r"(<body[^>]*>)", rf"\1\n{admin_bar}", rendered, count=1)
        return rendered

    # Block Theme (FSE) or Workshop Studio path
    tpl_candidates = {
        "home": ["home.html", "index.html"],
        "single": ["single.html", "index.html"],
        "page": ["page.html", "single.html", "index.html"],
        "archive": ["archive.html", "home.html", "index.html"],
        "search": ["search.html", "archive.html", "index.html"],
        "404": ["404.html", "index.html"],
    }.get(view_type, ["index.html"])

    tpl_path = next((theme_dir / "templates" / c for c in tpl_candidates if (theme_dir / "templates" / c).exists()), None)
    body_html = ""
    if tpl_path:
        raw_tpl = tpl_path.read_text(encoding="utf-8", errors="ignore")
        body_html = _render_block_template(raw_tpl, theme_dir, theme_slug, site_ctx, query, single_post)
        if archive_title and view_type in ("archive", "search"):
            body_html = body_html.replace(
                "<main",
                f'<div style="max-width:var(--wp--style--global--wide-size);margin:2rem auto 0;padding:0 24px;"><h1 style="margin:0;font-size:2rem;">{esc_html(archive_title)}</h1></div><main',
                1,
            )
    else:
        body_html = f"<main class='wp-block-group'><h1>{esc_html(site_title)}</h1><p>No template found in theme {esc_html(theme_slug)}.</p></main>"

    theme_css = _compile_theme_json_css(theme_dir, theme_slug)
    style_css_path = theme_dir / "style.css"
    style_link = ""
    if style_css_path.exists():
        st = style_css_path.stat()
        ver = f"{int(st.st_mtime)}_{st.st_size}"
        style_link = f'<link rel="stylesheet" href="/ws-content/themes/{esc_attr(theme_slug)}/style.css?ver={ver}" />'
    extra_head = "\n".join(str(x) for x in do_action("ws_head")) + "\n" + render_enqueued_head_assets()
    extra_footer = "\n".join(str(x) for x in do_action("ws_footer")) + "\n" + render_enqueued_footer_assets()

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_html(page_title)}</title>
  <meta name="description" content="{esc_attr(tagline)}" />
  <link rel="icon" type="image/png" href="/ws-admin/images/workshop-logo.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:opsz,wght@14..32,400..700&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet" />
  <style>{theme_css}</style>
  {style_link}
  {extra_head}
</head>
<body class="workshop-site theme-{esc_attr(theme_slug)}">
  {admin_bar}
  <div class="wp-site-blocks">
    {body_html}
  </div>
  {extra_footer}
  <script>
    (function() {{
      var sid = {repr(current_user.get("_session_id", "") if current_user else "")};
      if (sid) {{ try {{ sessionStorage.setItem("ws_sid", sid); }} catch (e) {{}} }}
      else {{ try {{ sid = sessionStorage.getItem("ws_sid") || ""; }} catch (e) {{}} }}
      if (!sid) return;
      document.querySelectorAll('a[href^="/ws-admin"], a[href^="/wp-admin"]').forEach(function(a) {{
        var href = a.getAttribute('href');
        if (!href || href.indexOf('ws_sid=') !== -1) return;
        a.setAttribute('href', href + (href.indexOf('?') === -1 ? '?' : '&') + 'ws_sid=' + encodeURIComponent(sid));
      }});
    }})();
  </script>
</body>
</html>"""
