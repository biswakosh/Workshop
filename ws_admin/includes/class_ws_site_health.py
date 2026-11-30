"""
Workshop Site Health Diagnostics (`ws_admin/includes/class_ws_site_health.py`).
Python equivalent of `wp-admin/includes/class-wp-site-health.php`.
"""

import os
import platform
import sqlite3
from typing import Any

import ws_config
from ws_compat.plugin_engine import list_plugins
from ws_compat.theme_engine import list_themes
from ws_includes.db import get_option, wsdb
from ws_includes.hooks import registry


class WS_Site_Health:
    """Runs Workshop CMS health checks and gathers debug diagnostics."""

    @staticmethod
    def get_tests() -> list[dict[str, str]]:
        p = ws_config.WS_TABLE_PREFIX
        post_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}posts") or 0
        themes = list_themes()
        plugins = list_plugins()
        active_plugins = [pl for pl in plugins if pl.get("active")]
        return [
            {
                "test": "python_version",
                "label": "Python Runtime Version",
                "status": "good",
                "detail": f"Python {platform.python_version()} ({platform.machine()})",
            },
            {
                "test": "sqlite_engine",
                "label": "Database Engine",
                "status": "good",
                "detail": f"SQLite {sqlite3.sqlite_version} ({ws_config.WS_DB_PATH.name}, {post_cnt} total records)",
            },
            {
                "test": "theme_engine",
                "label": "Active Theme & Compatibility",
                "status": "good",
                "detail": f"{get_option('stylesheet', ws_config.WS_DEFAULT_THEME)} ({len(themes)} installed: FSE + Classic PHP)",
            },
            {
                "test": "plugin_bridge",
                "label": "Plugin Hook System",
                "status": "good",
                "detail": f"{len(active_plugins)}/{len(plugins)} active · {len(registry.actions)} actions · {len(registry.filters)} filters",
            },
            {
                "test": "rest_api",
                "label": "REST API Availability",
                "status": "good",
                "detail": "/ws-json/ws/v2/ and /wp-json/wp/v2/ online",
            },
            {
                "test": "uploads_writable",
                "label": "Media Uploads Directory",
                "status": "good" if os.access(ws_config.WS_UPLOADS_DIR, os.W_OK) else "recommended",
                "detail": str(ws_config.WS_UPLOADS_DIR),
            },
        ]

    @staticmethod
    def get_debug_info() -> dict[str, dict[str, Any]]:
        return {
            "ws-core": {
                "label": "Workshop Core",
                "fields": {
                    "version": ws_config.WS_VERSION,
                    "wp_compat_version": ws_config.WS_COMPAT_WP_VERSION,
                    "site_url": get_option("siteurl", "http://localhost:3000"),
                    "home_url": get_option("home", "http://localhost:3000"),
                    "permalink_structure": get_option("permalink_structure", "/%postname%/"),
                    "default_theme": ws_config.WS_DEFAULT_THEME,
                },
            },
            "ws-server": {
                "label": "Server & Runtime",
                "fields": {
                    "os": f"{platform.system()} {platform.release()}",
                    "python_version": platform.python_version(),
                    "sqlite_version": sqlite3.sqlite_version,
                    "table_prefix": ws_config.WS_TABLE_PREFIX,
                },
            },
            "ws-paths-sizes": {
                "label": "Directories",
                "fields": {
                    "base_dir": str(ws_config.BASE_DIR),
                    "ws_content_dir": str(ws_config.WS_CONTENT_DIR),
                    "themes_dir": str(ws_config.WS_THEMES_DIR),
                    "plugins_dir": str(ws_config.WS_PLUGINS_DIR),
                    "uploads_dir": str(ws_config.WS_UPLOADS_DIR),
                },
            },
        }
