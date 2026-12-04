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
from ws_admin.icons import db_engine_icon, tech_icon, ui_icon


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


def render_framework_landing_showcase(theme_slug: str, site_ctx: dict[str, Any]) -> str:
    """
    Render a high-impact, interactive Framework Landing Page for Workshop.
    Exposes all 8 subsystems (CMS, FSE, 6-Engine SQL, App Studio, BaaS, public_html, OS Builder, WAF Shield).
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

    ready_drv = [k for k in SUPPORTED_DATABASES if is_driver_available(k)]
    drv_count = len(ready_drv) or 6
    asset_base = f"/ws-content/themes/{esc_attr(theme_slug)}/assets"

    return f"""
    <!-- Workshop Full-Stack Python Framework Landing Hero -->
    <section class="ws-fw-hero alignwide">
      <div class="ws-fw-hero-grid">
        <div class="ws-fw-hero-left">
          <div class="ws-fw-badge-pill">
            <span class="ws-fw-badge-dot"></span>
            <span>Workshop v{esc_html(ws_config.WS_VERSION)} · Open-Source Python Web Framework</span>
          </div>

          <h1 class="ws-fw-headline">The Python Web Framework with Native WordPress Parity.</h1>

          <p class="ws-fw-lead">
            Workshop bridges the developer and publisher divide: author with Gutenberg Full Site Editing or Classic PHP templates,
            run polyglot runtimes in cPanel <code>public_html</code>, mount Laravel &amp; React portals in App Studio,
            and query 6 SQL databases with 100% schema parity.
          </p>

          <div class="ws-fw-hero-actions">
            <a href="/ws-admin/" class="ws-fw-btn-primary">Launch Admin Control Panel →</a>
            <a href="#framework-pillars" class="ws-fw-btn-outline">Explore 8 Subsystems</a>
            <a href="/ws-json/ws/v2/" target="_blank" class="ws-fw-btn-outline">REST API v2 ↗</a>
          </div>

          <div class="ws-fw-metric-bar tabular-nums">
            <div class="ws-fw-metric-cell">
              <strong>6</strong>
              <span>SQL Engines</span>
            </div>
            <div class="ws-fw-metric-cell">
              <strong>FSE + PHP</strong>
              <span>Dual Theme Engine</span>
            </div>
            <div class="ws-fw-metric-cell">
              <strong>Polyglot</strong>
              <span>public_html Hosting</span>
            </div>
            <div class="ws-fw-metric-cell">
              <strong>WAF Shield</strong>
              <span>Real-Time Security</span>
            </div>
          </div>
        </div>

        <!-- Interactive Terminal Sandbox -->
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
              <button type="button" class="ws-fw-ttab is-active" data-term="cli">CLI Commands</button>
              <button type="button" class="ws-fw-ttab" data-term="fse">FSE theme.json</button>
              <button type="button" class="ws-fw-ttab" data-term="classic">Classic PHP</button>
              <button type="button" class="ws-fw-ttab" data-term="baas">BaaS REST API</button>
              <button type="button" class="ws-fw-ttab" data-term="proxy">public_html Proxy</button>
            </div>

            <div class="ws-fw-term-body">
              <pre class="ws-fw-term-code is-active" data-term-content="cli"><code><span class="c-comment"># 1. Start the Workshop server on port 3000</span>
<span class="c-cmd">python3 manage.py runserver 0.0.0.0:3000</span>

<span class="c-comment"># 2. Verify &amp; sync 12 WordPress core + enterprise tables</span>
<span class="c-cmd">python3 manage.py initdb</span>

<span class="c-comment"># 3. Create administrator credentials via terminal</span>
<span class="c-cmd">python3 manage.py createsuperuser</span>

<span class="c-comment"># 4. Publish live HTTPS tunnel over Wi-Fi worldwide</span>
<span class="c-cmd">python3 Tunnel/tunnel_manager.py --provider cloudflare</span></code></pre>

              <pre class="ws-fw-term-code" data-term-content="fse"><code><span class="c-comment">/* ws-content/themes/workshop-studio/theme.json */</span>
&#123;
  <span class="c-key">"$schema"</span>: <span class="c-str">"https://schemas.wp.org/trunk/theme.json"</span>,
  <span class="c-key">"version"</span>: <span class="c-num">3</span>,
  <span class="c-key">"settings"</span>: &#123;
    <span class="c-key">"color"</span>: &#123;
      <span class="c-key">"palette"</span>: [
        &#123; <span class="c-key">"slug"</span>: <span class="c-str">"accent"</span>, <span class="c-key">"color"</span>: <span class="c-str">"#b45309"</span> &#125;,
        &#123; <span class="c-key">"slug"</span>: <span class="c-str">"surface"</span>, <span class="c-key">"color"</span>: <span class="c-str">"#f8fafc"</span> &#125;
      ]
    &#125;
  &#125;
&#125;</code></pre>

              <pre class="ws-fw-term-code" data-term-content="classic"><code><span class="c-comment">&lt;?php /* ws-content/themes/workshop-classic/index.php */ ?&gt;</span>
<span class="c-fn">&lt;?php get_header(); ?&gt;</span>
&lt;main class="content"&gt;
  <span class="c-fn">&lt;?php while ( have_posts() ) : the_post(); ?&gt;</span>
    &lt;h1&gt;<span class="c-fn">&lt;?php the_title(); ?&gt;</span>&lt;/h1&gt;
    &lt;div class="entry"&gt;<span class="c-fn">&lt;?php the_content(); ?&gt;</span>&lt;/div&gt;
  <span class="c-fn">&lt;?php endwhile; ?&gt;</span>
&lt;/main&gt;
<span class="c-fn">&lt;?php get_sidebar(); ?&gt;</span> <span class="c-fn">&lt;?php get_footer(); ?&gt;</span></code></pre>

              <pre class="ws-fw-term-code" data-term-content="baas"><code><span class="c-comment"># Query auto-generated BaaS REST collection in Python</span>
<span class="c-cmd">curl -X GET "http://localhost:3000/ws-json/app/v1/customers" \</span>
  -H <span class="c-str">"Authorization: Bearer ws_live_token"</span> \
  -H <span class="c-str">"Accept: application/json"</span>

<span class="c-comment"># Native WordPress REST API v2 parity</span>
<span class="c-cmd">curl -X GET "http://localhost:3000/ws-json/ws/v2/posts"</span></code></pre>

              <pre class="ws-fw-term-code" data-term-content="proxy"><code><span class="c-comment"># public_html/.htaccess routing to background process</span>
RewriteEngine On
RewriteCond %&#123;REQUEST_FILENAME&#125; !-f
RewriteRule ^api/(.*)$ http://127.0.0.1:8080/$1 [P,L]

<span class="c-comment"># Background daemons: PHP, Python WSGI, Node, Go, Rust</span>
<span class="c-cmd">python3 -m gunicorn app:app --bind 127.0.0.1:8080</span></code></pre>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Platform Subsystems Bento Grid -->
    <section id="framework-pillars" class="ws-fw-section alignwide">
      <div class="ws-fw-sec-head">
        <div>
          <p class="ws-fw-kicker">Platform Architecture</p>
          <h2 class="ws-fw-sec-title">Eight Native Subsystems Built Into Workshop</h2>
          <p class="ws-fw-sec-sub">A unified full-stack environment where every layer connects seamlessly.</p>
        </div>
        <div class="ws-fw-filter-bar" role="tablist" aria-label="Filter Platform Pillars">
          <button type="button" class="ws-fw-filter-btn is-active" data-fw-filter="all">All Pillars (8)</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="cms">CMS &amp; Design</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="studio">Studio &amp; BaaS</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="data">6 SQL Engines</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="host">public_html Hosting</button>
          <button type="button" class="ws-fw-filter-btn" data-fw-filter="ops">Security &amp; OS</button>
        </div>
      </div>

      <div class="ws-fw-bento-grid" id="wsFwBentoGrid">
        <article class="ws-fw-bento-card" data-fw-cat="cms">
          <div class="ws-fw-card-top">
            <span class="ws-fw-num tabular-nums">01</span>
            <span class="ws-fw-tag">Publishing Core</span>
          </div>
          <h3>Editorial CMS, Gutenberg &amp; WXR</h3>
          <p>Author with block and HTML workflows, edit URL slugs, organize categories and tags, compare and restore automatic post revisions, and import/export standard WordPress WXR XML archives.</p>
          <div class="ws-fw-card-foot">
            <code>/ws-admin/edit</code>
            <a href="/ws-admin/post-new">Write Post →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="cms">
          <div class="ws-fw-card-top">
            <span class="ws-fw-num tabular-nums">02</span>
            <span class="ws-fw-tag">Design &amp; Bridge</span>
          </div>
          <h3>Dual Theme Engine, FSE &amp; Hooks</h3>
          <p>Render Gutenberg Block Themes (<code>theme.json</code>, style variations) and Classic PHP Themes side-by-side in Python, paired with WordPress hooks (<code>add_action</code>, <code>add_filter</code>, shortcodes).</p>
          <div class="ws-fw-card-foot">
            <code>theme.json + PHP</code>
            <a href="/ws-admin/site-editor">Site Editor →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="data">
          <div class="ws-fw-card-top">
            <span class="ws-fw-num tabular-nums">03</span>
            <span class="ws-fw-tag">Data Layer</span>
          </div>
          <h3>6-Engine SQL Database Studio</h3>
          <p>Switch seamlessly between SQLite WAL, MySQL, MariaDB, PostgreSQL, SQL Server, and Oracle with 12-table WordPress schema parity, visual row editor, interactive SQL Console, and Dump/Restore.</p>
          <div class="ws-fw-card-foot">
            <code>{esc_html(db['engine'].upper())} · {par['parity_percent']}% Parity</code>
            <a href="/ws-admin/database">SQL Studio →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="studio">
          <div class="ws-fw-card-top">
            <span class="ws-fw-num tabular-nums">04</span>
            <span class="ws-fw-tag">App Runtime</span>
          </div>
          <h3>App Studio &amp; Registrar DNS</h3>
          <p>Mount and run Laravel MVC, React Vite, Node Express, Python Flask/Django, or Android PWA apps on <code>/apps/&lt;slug&gt;/</code> or your homepage, paired with per-app <code>.env</code> secrets and Cloudflare/Namecheap routing.</p>
          <div class="ws-fw-card-foot">
            <code>{len(apps)} Mounted Apps</code>
            <a href="/ws-admin/app-studio">Open Studio →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="studio">
          <div class="ws-fw-card-top">
            <span class="ws-fw-num tabular-nums">05</span>
            <span class="ws-fw-tag">Headless API</span>
          </div>
          <h3>BaaS Data Models, REST &amp; Webhooks</h3>
          <p>Define dynamic typed data models with auto-generated CRUD REST endpoints (<code>/ws-json/app/v1/*</code>), full WordPress REST API v2 parity, scoped API bearer keys, and outbound HTTP webhooks.</p>
          <div class="ws-fw-card-foot">
            <code>{len(cols)} BaaS Models</code>
            <a href="/ws-admin/baas-models">Data Models →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="host">
          <div class="ws-fw-card-top">
            <span class="ws-fw-num tabular-nums">06</span>
            <span class="ws-fw-tag">Polyglot Hosting</span>
          </div>
          <h3>public_html cPanel &amp; Supervisor</h3>
          <p>Folder-isolated hosting with inline Code Editor, ZIP extraction, chmod, custom virtual hosts, and managed background process daemons for PHP, Python, Node, TypeScript, Go, Rust, and Ruby.</p>
          <div class="ws-fw-card-foot">
            <code>{len(pub_proj)} Projects</code>
            <a href="/ws-admin/public-html">File Manager →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="ops">
          <div class="ws-fw-card-top">
            <span class="ws-fw-num tabular-nums">07</span>
            <span class="ws-fw-tag">Cross-Platform</span>
          </div>
          <h3>Desktop &amp; Mobile OS App Builder</h3>
          <p>Package any mounted Studio app or BaaS collection into standalone Windows (<code>.exe</code>), macOS (<code>.dmg</code>), Linux (<code>.deb</code>), or Android APK/PWA bundles backed by Workshop APIs.</p>
          <div class="ws-fw-card-foot">
            <code>5 OS Build Targets</code>
            <a href="/ws-admin/app-builder">OS Builder →</a>
          </div>
        </article>

        <article class="ws-fw-bento-card" data-fw-cat="ops">
          <div class="ws-fw-card-top">
            <span class="ws-fw-num tabular-nums">08</span>
            <span class="ws-fw-tag">Security &amp; Edge</span>
          </div>
          <h3>WAF Shield, RBAC &amp; Cloudflare Tunnel</h3>
          <p>Guard routes with real-time SQLi/XSS/Traversal WAF rules, 5 role tiers, GDPR export, scheduled cron automation, and instant public HTTPS worldwide via Cloudflare Named Tunnels.</p>
          <div class="ws-fw-card-foot">
            <code>Real-Time WAF Active</code>
            <a href="/ws-admin/security">Security Center →</a>
          </div>
        </article>
      </div>
    </section>

    <!-- Interactive Platform Interface Showcase (Tabbed Gallery) -->
    <section class="ws-fw-section alignwide">
      <div class="ws-fw-gallery-wrap">
        <div class="ws-fw-sec-head" style="margin-bottom:1rem;">
          <div>
            <p class="ws-fw-kicker">Interface Showcase</p>
            <h2 class="ws-fw-sec-title">Explore the Unified Workshop Workspace</h2>
            <p class="ws-fw-sec-sub">Click through real workspace interfaces captured live from this Workshop instance.</p>
          </div>
          <div class="ws-fw-gallery-tabs" role="tablist" aria-label="Screenshot Gallery Switcher">
            <button type="button" class="ws-fw-gtab is-active" data-shot="dash">1. Dashboard Overview</button>
            <button type="button" class="ws-fw-gtab" data-shot="studio">2. App Studio</button>
            <button type="button" class="ws-fw-gtab" data-shot="pub">3. public_html cPanel</button>
            <button type="button" class="ws-fw-gtab" data-shot="db">4. Database Studio</button>
          </div>
        </div>

        <div class="ws-fw-gallery-stage">
          <div class="ws-fw-shot-slide is-active" data-shot-slide="dash">
            <div class="ws-fw-shot-frame">
              <img src="{asset_base}/dashboard-overview.jpg" alt="Enterprise Activity Overview Dashboard" />
            </div>
            <div class="ws-fw-shot-caption">
              <h4>1. Enterprise Activity Overview Dashboard</h4>
              <p>Real-time KPI metrics, SVG platform telemetry chart, and multi-module activity feeds covering Studio, Public html, Posts, Plugins, and Databases.</p>
              <a href="/ws-admin/" class="ws-fw-btn-outline ws-fw-btn-sm">Launch Dashboard →</a>
            </div>
          </div>

          <div class="ws-fw-shot-slide" data-shot-slide="studio">
            <div class="ws-fw-shot-frame">
              <img src="{asset_base}/studio-runtime.jpg" alt="App Studio and Multi-Framework Runtime" />
            </div>
            <div class="ws-fw-shot-caption">
              <h4>2. App Studio &amp; Multi-Framework Runtime</h4>
              <p>Publish Laravel, React, Node.js, Python &amp; Android PWA apps on custom subdomains or mount directly to your homepage with registrar DNS setup.</p>
              <a href="/ws-admin/app-studio" class="ws-fw-btn-outline ws-fw-btn-sm">Open Studio →</a>
            </div>
          </div>

          <div class="ws-fw-shot-slide" data-shot-slide="pub">
            <div class="ws-fw-shot-frame">
              <img src="{asset_base}/public-html-cpanel.jpg" alt="public_html File Manager and Polyglot Hosting" />
            </div>
            <div class="ws-fw-shot-caption">
              <h4>3. public_html cPanel &amp; Polyglot Hosting</h4>
              <p>Folder-isolated hosting with live File Manager, code editor, ZIP archiving, multi-language backend runtime, and custom domain bindings.</p>
              <a href="/ws-admin/public-html" class="ws-fw-btn-outline ws-fw-btn-sm">Open File Manager →</a>
            </div>
          </div>

          <div class="ws-fw-shot-slide" data-shot-slide="db">
            <div class="ws-fw-shot-frame">
              <img src="{asset_base}/database-studio.jpg" alt="Multi-Engine Database &amp; Project SQL Studio" />
            </div>
            <div class="ws-fw-shot-caption">
              <h4>4. Multi-Engine Database &amp; Project SQL Studio</h4>
              <p>Manage SQLite, MySQL, MariaDB, PostgreSQL, SQL Server &amp; Oracle plus auto-provisioned per-project databases via an interactive SQL console.</p>
              <a href="/ws-admin/database" class="ws-fw-btn-outline ws-fw-btn-sm">Open SQL Studio →</a>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Interactive Live REST API Probe Explorer -->
    <section class="ws-fw-section alignwide">
      <div class="ws-fw-probe-card">
        <div class="ws-fw-probe-head">
          <div>
            <p class="ws-fw-kicker">Live Verification</p>
            <h3 style="margin:0;font-size:1.3rem;font-weight:700;">Interactive REST API &amp; Runtime Probe</h3>
            <p class="ws-muted" style="margin:4px 0 0;font-size:0.92rem;">Execute real HTTP GET requests against this live Workshop instance.</p>
          </div>
          <div class="ws-fw-probe-controls">
            <select id="wsFwProbeSelect" aria-label="Select REST Endpoint">
              <option value="/ws-json/ws/v2/posts">/ws-json/ws/v2/posts (Articles)</option>
              <option value="/ws-json/ws/v2/pages">/ws-json/ws/v2/pages (Pages)</option>
              <option value="/ws-json/ws/v2/categories">/ws-json/ws/v2/categories (Taxonomies)</option>
              <option value="/ws-json/ws/v2/types">/ws-json/ws/v2/types (Post Types)</option>
            </select>
            <button type="button" id="wsFwProbeRunBtn" class="ws-fw-btn-primary" style="padding:8px 14px;font-size:0.86rem;">Execute Live Probe</button>
          </div>
        </div>
        <pre id="wsFwProbeOutput" class="ws-fw-probe-pre">Select an endpoint above and click "Execute Live Probe" to fetch live JSON from this Workshop server.</pre>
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

      // 2. Pillars filter switcher
      var filterBtns = document.querySelectorAll('.ws-fw-filter-btn');
      var bentoCards = document.querySelectorAll('#wsFwBentoGrid .ws-fw-bento-card');
      filterBtns.forEach(function(btn) {
        btn.addEventListener('click', function() {
          var target = btn.getAttribute('data-fw-filter');
          filterBtns.forEach(function(b) { b.classList.remove('is-active'); });
          btn.classList.add('is-active');
          bentoCards.forEach(function(card) {
            var cat = card.getAttribute('data-fw-cat');
            card.style.display = (target === 'all' || target === cat) ? '' : 'none';
          });
        });
      });

      // 3. Screenshot Gallery Tab Switcher
      var shotTabs = document.querySelectorAll('.ws-fw-gtab');
      var shotSlides = document.querySelectorAll('.ws-fw-shot-slide');
      shotTabs.forEach(function(tab) {
        tab.addEventListener('click', function() {
          var target = tab.getAttribute('data-shot');
          shotTabs.forEach(function(t) { t.classList.remove('is-active'); });
          tab.classList.add('is-active');
          shotSlides.forEach(function(slide) {
            slide.classList.toggle('is-active', slide.getAttribute('data-shot-slide') === target);
          });
        });
      });

      // 4. Live REST Probe
      var probeBtn = document.getElementById('wsFwProbeRunBtn');
      var probeSel = document.getElementById('wsFwProbeSelect');
      var probeOut = document.getElementById('wsFwProbeOutput');
      if (probeBtn && probeSel && probeOut) {
        probeBtn.addEventListener('click', function() {
          var url = probeSel.value;
          probeOut.textContent = 'Sending GET ' + url + ' ...';
          fetch(url)
            .then(function(r) { return r.json().then(function(d) { return { status: r.status, data: d }; }); })
            .then(function(res) {
              var str = JSON.stringify(res.data, null, 2);
              if (str.length > 1100) str = str.slice(0, 1100) + '\\n... (truncated preview)';
              probeOut.textContent = 'HTTP ' + res.status + ' OK · GET ' + url + '\\n\\n' + str;
            })
            .catch(function(e) {
              probeOut.textContent = 'Request failed: ' + e.message;
            });
        });
      }
    })();
    </script>"""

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
    .ws-header-wrap {{ border-bottom: 1px solid rgba(15,23,42,0.08); background: rgba(255,255,255,0.92); backdrop-filter: blur(8px); }}
    .ws-header-inner {{ max-width: var(--wp--style--global--wide-size); margin: 0 auto; padding: 18px 24px; display: flex; align-items: center; justify-content: space-between; gap: 24px; flex-wrap: wrap; }}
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
        if part_file.exists():
            part_raw = part_file.read_text(encoding="utf-8", errors="ignore")
            inner = _render_block_template(part_raw, theme_dir, theme_slug, site_ctx, query, single_post, depth + 1)
            if slug == "header":
                hdr_img = str(get_option("ws_custom_header_image", "")).strip()
                banner = f'<div class="ws-custom-header-banner"><img src="{esc_url(hdr_img)}" alt="Header" /></div>' if hdr_img else ""
                return f'<header class="ws-header-wrap">{inner}</header>{banner}'
            if slug == "footer":
                return f'<footer class="ws-footer-wrap">{inner}</footer>'
            return inner
        return ""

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
    out = re.sub(
        r"<!--\s*wp:site-logo(?:\s+\{.*?\})?\s*/-->",
        f'<a href="/" class="ws-site-logo"><img src="{esc_url(logo_url)}" alt="{site_title}" style="height:40px;width:40px;object-fit:contain;border-radius:6px;" /></a>' if logo_url else "",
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
) -> str:
    """Render any public frontend view using the active Theme (Native, Block Theme, or Classic PHP Theme)."""
    theme_slug = get_option("stylesheet", ws_config.WS_DEFAULT_THEME)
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
    style_link = f'<link rel="stylesheet" href="/ws-content/themes/{esc_attr(theme_slug)}/style.css" />' if (theme_dir / "style.css").exists() else ""
    extra_head = "\n".join(str(x) for x in do_action("ws_head")) + "\n" + render_enqueued_head_assets()
    extra_footer = "\n".join(str(x) for x in do_action("ws_footer")) + "\n" + render_enqueued_footer_assets()

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_html(page_title)}</title>
  <meta name="description" content="{esc_attr(tagline)}" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400..700;1,9..40,400..600&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet" />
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
