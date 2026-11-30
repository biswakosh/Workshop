# Workshop CMS

**Workshop** is a free, open-source Content Management System written in Python with a Django-style project layout (`manage.py`, `workshop/`, `ws_includes/`, `ws_compat/`, `ws_admin/`, `ws-content/`), built for speed, clean branding, and full compatibility with WordPress themes, WXR exports, and plugins.

## Key Features

- **100% Python Architecture**: Clean MVC/MTV structure with `manage.py`, `workshop/settings.py`, `workshop/urls.py`, `workshop/wsgi.py`, and SQLite (`ws_posts`, `ws_postmeta`, `ws_options`, `ws_users`, `ws_comments`, `ws_terms`, `ws_term_taxonomy`, `ws_term_relationships`).
- **WordPress Theme Compatibility (`ws_compat/theme_engine.py`)**:
  - **Block Themes (FSE)**: Native rendering of `theme.json`, style variations (`styles/*.json`), `templates/*.html`, `parts/*.html`, and `patterns/*.php` (including `twentytwentyfive`, `twentytwentyfour`, and `workshop-studio`).
  - **Classic PHP Themes**: Transpiler/evaluator for `header.php`, `footer.php`, `index.php`, `single.php`, `page.php`, and WordPress Loop template tags.
  - **ZIP Theme Installer**: Upload and activate `.zip` theme archives directly from **Appearance → Themes**.
- **WordPress Plugin & Hook Compatibility (`ws_compat/plugin_engine.py`)**:
  - Supports native Python plugins (`ws-content/plugins/*.py`) and WordPress PHP plugins (`*.php` + `.zip` uploads).
  - Bridges `add_action`, `do_action`, `add_filter`, `apply_filters`, `add_shortcode`, `register_post_type`, `register_taxonomy`, and `add_menu_page`.
- **Full Workshop Admin (`/ws-admin/`)**:
  - Dashboard, Posts & Pages with Block Editor, Categories & Tags, Media Library with file uploads, Comments moderation, Appearance (Themes, Live Customizer, Menus, Theme File Editor), Plugins & Plugin File Editor, Users & Roles, Tools (WXR XML Import/Export & Site Health), and Settings.
- **REST API**: `/ws-json/ws/v2/` (with `/wp-json/wp/v2/` compatibility aliases).

## Quick Start

```bash
python3 manage.py runserver 0.0.0.0:3000
```

- **Public Site**: `http://localhost:3000/`
- **Admin Dashboard**: `http://localhost:3000/ws-admin/`
- **Default Admin Login**: `admin` / `workshop2026`
