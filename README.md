<div align="center">

<a href="https://github.com/biswakosh/Workshop">
  <img src="./1d488a7c-fa71-4752-bbe2-85be55827453.webp" alt="Workshop CMS — Open-Source Publishing, App Studio & Polyglot Hosting Platform" width="100%" />
</a>

<br />
<br />

<img src="./public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop CMS Logo" width="88" />

<h1>Workshop CMS</h1>

<p>
  <strong>The Ultimate All-in-One Open-Source Python CMS, Multi-Framework App Studio &amp; cPanel Web Hosting Platform</strong>
</p>

<p>
  Publish lightning-fast WordPress-compatible websites, launch Laravel / React / Node.js / Python / Android apps on dedicated subdomains or root domains, manage isolated <code>public_html</code> polyglot hosting folders, and auto-provision per-project SQL databases — all from one unified, super-fast control panel.
</p>

<p>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="#wordpress-compatibility"><img src="https://img.shields.io/badge/WordPress_6.x-Schema_%26_Theme_Parity-21759B?style=for-the-badge&logo=wordpress&logoColor=white" alt="WordPress Compatibility" /></a>
  <a href="#app-studio--multi-os-publishing"><img src="https://img.shields.io/badge/App_Studio-Laravel%20%7C%20React%20%7C%20Node%20%7C%20Android-F59E0B?style=for-the-badge" alt="Multi-Framework App Studio" /></a>
  <a href="#multi-engine--per-project-databases"><img src="https://img.shields.io/badge/Databases-SQLite%20%7C%20MySQL%20%7C%20PostgreSQL-10B981?style=for-the-badge" alt="Multi-Engine SQL" /></a>
  <a href="#automatic-update-system"><img src="https://img.shields.io/badge/Updates-One_Click_OTA-8B5CF6?style=for-the-badge" alt="One-Click OTA Updates" /></a>
  <a href="./license.txt"><img src="https://img.shields.io/badge/License-GPLv2%2B-0F172A?style=for-the-badge" alt="GPLv2+ License" /></a>
</p>

<p>
  <a href="#-interface-showcase">Screenshots</a> &nbsp;&bull;&nbsp;
  <a href="#-core-platform-capabilities">Capabilities</a> &nbsp;&bull;&nbsp;
  <a href="#-60-second-quick-start">Quick Start</a> &nbsp;&bull;&nbsp;
  <a href="#-app-studio--subdomain-publishing">App Studio</a> &nbsp;&bull;&nbsp;
  <a href="#-public_html-cpanel-hosting">cPanel Hosting</a> &nbsp;&bull;&nbsp;
  <a href="#-database-studio">SQL Studio</a> &nbsp;&bull;&nbsp;
  <a href="#-automatic-update-system">Updates</a> &nbsp;&bull;&nbsp;
  <a href="#-contributing">Contributing</a>
</p>

</div>

---

## Why Workshop CMS?

Traditional content management systems only publish blog posts. Hosting panels only manage files. Cloud builders lock you into proprietary ecosystems. 

**Workshop CMS** merges all four into a single self-hosted Python platform that installs in under a minute with **zero heavy dependency chains**:

| What You Need | How Workshop CMS Delivers It |
| :--- | :--- |
| **Familiar Website Publishing** | Full 12-table WordPress schema parity, Block Themes (`theme.json`), Classic PHP Theme bridge, FSE Site Editor, Customizer, Widgets, Menus, WXR XML Import/Export, and 9 Admin Color Schemes. |
| **Multi-Framework App Studio** | Run & deploy **Laravel MVC/Blade**, **React + Vite**, **Node.js**, **Python**, and **Android PWA / Native** demo apps across dedicated subdomains or directly on your main homepage (`/`). |
| **cPanel-Style `public_html` Hosting** | Organize multiple independent projects inside isolated folders under `public_html/`, run **PHP, Python, Node.js, TypeScript, Go, C/C++, Ruby**, edit code live, and bind custom domains with DNS setup guides. |
| **Automatic Project Databases** | Every project created or started in **Studio** or **Public html** automatically provisions and binds an isolated SQLite database (or links external MySQL / PostgreSQL), complete with a browser SQL Studio. |
| **One-Click OTA Updates** | Built-in update notification system under Sidebar Settings (`/ws-admin/settings?tab=updates`) checks GitHub releases, downloads patches, and upgrades your software instantly. |

---

## Interface Showcase

Explore the unified **Workshop CMS Control Panel** — featuring a dedicated **Dashboard**, **Studio**, and **Public html** right at the top of your navigation sidebar with full icon sub-categories:

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="./docs/screenshots/dashboard-overview.jpg">
        <img src="./docs/screenshots/dashboard-overview.jpg" alt="Workshop CMS Dashboard Activity Overview" width="100%" />
      </a>
      <p align="center">
        <strong>1. Enterprise Activity Overview Dashboard</strong><br />
        <sub>Real-time KPI metrics, SVG platform telemetry chart, and multi-module activity feeds covering Studio, Public html, Posts, Plugins, and Databases.</sub>
      </p>
    </td>
    <td width="50%" valign="top">
      <a href="./docs/screenshots/studio-runtime.jpg">
        <img src="./docs/screenshots/studio-runtime.jpg" alt="Workshop CMS App Studio & Subdomain Router" width="100%" />
      </a>
      <p align="center">
        <strong>2. App Studio &amp; Multi-Framework Runtime</strong><br />
        <sub>Publish Laravel, React, Node.js, Python &amp; Android PWA apps on custom subdomains or mount directly to your homepage with registrar DNS setup.</sub>
      </p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="./docs/screenshots/public-html-cpanel.jpg">
        <img src="./docs/screenshots/public-html-cpanel.jpg" alt="Workshop CMS Public html cPanel & Polyglot Runtime" width="100%" />
      </a>
      <p align="center">
        <strong>3. Public html cPanel &amp; Polyglot Hosting</strong><br />
        <sub>Folder-isolated hosting with live File Manager, code editor, ZIP archiving, multi-language backend runtime, and custom domain bindings.</sub>
      </p>
    </td>
    <td width="50%" valign="top">
      <a href="./docs/screenshots/database-studio.jpg">
        <img src="./docs/screenshots/database-studio.jpg" alt="Workshop CMS Multi-Engine Database & Project SQL Studio" width="100%" />
      </a>
      <p align="center">
        <strong>4. Multi-Engine Database &amp; Project SQL Studio</strong><br />
        <sub>Manage SQLite, MySQL, MariaDB, PostgreSQL, SQL Server &amp; Oracle plus auto-provisioned per-project databases via an interactive SQL console.</sub>
      </p>
    </td>
  </tr>
</table>

---

## Core Platform Capabilities

### 1. WordPress-Compatible CMS Core
- **Complete Admin Workflow**: Posts, Pages, Custom Taxonomies, Categories, Tags, Media Library, Comments moderation, Users & Roles, Revision History, and Scheduled Cron (`ws_cron.py`).
- **Themes & Full Site Editing (FSE)**: Supports both modern `theme.json` Block Themes and classic PHP templates via the built-in PHP compatibility bridge (`ws_compat/php_bridge.py`), ZIP theme uploads, Font Library, Customizer, Header/Background, and Theme File Editor.
- **Plugins & Hook System**: Action/Filter hook registry (`ws_includes/hooks.py`), shortcodes, plugin ZIP installer, and plugin admin subpages.
- **Migration & SEO**: Built-in WXR XML importer/exporter, automatic `sitemap.xml`, RSS/Atom feeds (`/feed/`), SEO Permalinks, and GDPR Privacy/Data Export tools.

### 2. App Studio & Subdomain Publishing
- **Polyglot Application Frameworks**: Scaffold, preview, start, and publish **Laravel MVC / Blade**, **React + Vite**, **Node.js**, **Python**, and **Android PWA** projects directly inside **Studio** (`/ws-admin/app-studio`).
- **Flexible Routing Modes**:
  - Serve projects at `/apps/<slug>/`
  - Bind projects to dedicated **subdomains** (e.g. `demo-android.yourdomain.com`)
  - Mount any Studio app directly onto your **primary homepage (`/`)** with one click
- **Registrar DNS Integration**: Step-by-step A / CNAME / TXT verification setup for **Cloudflare, Namecheap, GoDaddy, Hostinger, Porkbun, AWS Route53, and DigitalOcean**.
- **Desktop & OS App Builder**: Package projects for Windows, macOS, Linux, and Android (`/ws-admin/app-builder`) with icon configuration and build manifests.
- **Built-in Demo Ready**: Ships with a working **`demo-android`** mobile/PWA showcase app pre-configured so you can verify subdomain routing and live runtime execution immediately.

### 3. `public_html` cPanel Hosting
- **Isolated Multi-Folder Projects**: Create unlimited separate folders inside `public_html/` (including a verified live **`demo-live-suite`** multi-stack test app) — each folder acts as its own independent website or application root.
- **Full cPanel File Manager**: Browse breadcrumbs, upload multi-file drops or `.zip` archives with ZipSlip protection, extract/compress archives, rename/copy/move, `chmod` permissions, and edit code in-browser.
- **Live Polyglot Runtime (`/ws-admin/public-html?tab=runtime`)**: Detect and run backend tasks, packages, and background services in **PHP, Python, Node.js, TypeScript, Go, C/C++, and Ruby**.
- **Per-Folder Domain Roots**: Map any registrar domain or subdomain directly to a specific `public_html/<folder>` document root with `.htaccess` rules and SPA fallback toggles.

### 4. Multi-Engine & Project SQL Studio
- **6 Supported SQL Dialects**: Run Workshop Core on **SQLite** (zero config), **MySQL**, **MariaDB**, **PostgreSQL**, **Microsoft SQL Server**, or **Oracle** (`/ws-admin/setup-config`).
- **Auto-Provisioned Project Databases**: Creating or starting a project in **Studio** or **Public html** automatically creates and wires an isolated project SQLite `.db` (plus starter tables & `.env` `DATABASE_URL`) — or connects your external MySQL / PostgreSQL server.
- **Inline Browser SQL Studio (`/ws-admin/database?tab=projects`)**: Inspect tables, run `SELECT`/`INSERT`/`UPDATE`/DDL queries, view row previews, create custom tables visually, and export/import `.sql` dumps with automatic `wp_*` prefix remapping.

### 5. Automatic Update System
- **GitHub Release Checker**: The settings update panel (`/ws-admin/settings?tab=updates`) automatically queries the GitHub repository releases API to verify if a newer version of Workshop CMS is available.
- **One-Click Installation**: Download and apply updates directly through the admin panel without manual FTP or command-line friction.

---

## 60-Second Quick Start

Run Workshop CMS locally on Windows, macOS, or Linux using Python **3.11+**:

```bash
# 1. Clone the open-source repository
git clone https://github.com/biswakosh/Workshop.git
cd Workshop

# 2. Initialize & seed the SQLite database (WordPress-parity schema + demo content)
python3 manage.py migrate

# 3. Verify system configuration
python3 manage.py check

# 4. Launch the development server on port 3000
python3 manage.py runserver 0.0.0.0:3000
```

Once running, open your browser:

| Interface | URL |
| :--- | :--- |
| **Public Website** | `http://127.0.0.1:3000/` |
| **Admin Control Panel** | `http://127.0.0.1:3000/ws-admin/` |
| **App Studio** | `http://127.0.0.1:3000/ws-admin/app-studio` |
| **Public html Hosting** | `http://127.0.0.1:3000/ws-admin/public-html` |
| **Database Studio** | `http://127.0.0.1:3000/ws-admin/database?tab=projects` |
| **Update Center** | `http://127.0.0.1:3000/ws-admin/settings?tab=updates` |
| **REST API Root** | `http://127.0.0.1:3000/ws-json/ws/v2/` |

> **Security Tip:** Before deploying to a public server, update `ws_config.py` with strong cryptographic salts (`WS_SECRET_KEY`), change the administrator password under **Users -> Profile**, and enable your external SQL engine or WAF rules under **Settings -> Security**.

---

## Architecture Overview

```text
Workshop/
├── manage.py                  # CLI entry point (runserver, migrate, check)
├── passenger_wsgi.py          # Shared hosting / cPanel WSGI entrypoint
├── ws_config.py               # Active DB engine, table prefix & site config
├── ws_index.py                # Public site request entry & router
├── ws_login.py                # Authentication, registration & password reset
├── workshop/                  # Core HTTP server, URL dispatcher & WSGI handler
├── ws_includes/               # Core engine (DB dialects, Project DB, Hooks, Query, REST API, Domains)
├── ws_compat/                 # WordPress PHP/Theme/Plugin bridge, Studio & Public html runtimes
├── ws_admin/                  # Modular Admin UI (Dashboard, Studio, Public html, Database, Security)
├── public_html/               # cPanel-style multi-folder web root & live hosted projects
├── ws-content/                # SQLite DB, themes, plugins & media uploads
└── docs/screenshots/          # Interface showcase assets for documentation
```

---

## REST & Headless BaaS API

Workshop CMS exposes both **WordPress-compatible REST endpoints** and **Headless Backend-as-a-Service (BaaS)** routes:

```text
GET  /ws-json/ws/v2/posts          # Query published posts (also /wp-json/wp/v2/posts)
GET  /ws-json/ws/v2/pages          # Query pages
GET  /ws-json/ws/v2/categories     # Taxonomy terms
GET  /ws-json/ws/v2/users          # Public user profiles
GET  /ws-json/baas/v1/<model>      # Dynamic custom Backend Data Models CRUD
POST /ws-json/baas/v1/<model>      # Authenticated record creation via Scoped API Keys
```

---

## Roadmap & Ecosystem

- [x] WordPress 6.x Core Schema Parity & Dual Theme/Plugin Bridge
- [x] Smart Enterprise Overview Dashboard with SVG Charts & Live Activity Streams
- [x] Multi-Framework App Studio (Laravel, React, Node.js, Python, Android PWA)
- [x] cPanel `public_html` Isolated Folders & Polyglot Backend Runtime
- [x] Multi-Engine SQL & Auto-Provisioned Project Database Studio
- [x] Custom Domain & Subdomain Registrar DNS Integration
- [x] GitHub Release OTA Update Notifier & Updater
- [ ] Containerized One-Click Cloud Export (Docker & Compose Generator)
- [ ] Built-in Visual Drag-and-Drop Page Builder Blocks Marketplace

---

## Contributing

Contributions make open-source software thrive! Whether you are fixing a bug, improving WordPress theme compatibility, adding runtime templates, or translating documentation:

1. **Fork** the repository (`https://github.com/biswakosh/Workshop`)
2. **Create** your feature branch (`git checkout -b feature/amazing-addition`)
3. **Verify** syntax & health (`python3 manage.py check`)
4. **Commit** your changes and open a **Pull Request**

Found an issue or want to propose a feature? [**Open an Issue on GitHub &rarr;**](https://github.com/biswakosh/Workshop/issues)

---

## License

Workshop CMS is free, open-source software licensed under the **GNU General Public License v2.0 or later (GPLv2+)**. See [`license.txt`](./license.txt) for the full license text.

<br />

<div align="center">
  <strong>Built for creators, developers, and self-hosters everywhere.</strong><br />
  <sub>If Workshop CMS helps you build faster, consider giving the repository a star on GitHub!</sub>
</div>
