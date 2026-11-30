"""
Workshop CMS Configuration (Python equivalent of wp-config.php).
Defines database path, table prefix, content paths, security keys, and defaults.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

WS_VERSION = "1.0.0"
WS_COMPAT_WP_VERSION = "6.7"

# Database configuration (SQLite by default; zero external dependencies)
WS_DB_PATH = os.environ.get("WS_DB_PATH", str(BASE_DIR / "ws-content" / "workshop.db"))
WS_TABLE_PREFIX = os.environ.get("WS_TABLE_PREFIX", "ws_")

# Security & Session Secret Key
WS_SECRET_KEY = os.environ.get(
    "WS_SECRET_KEY",
    "workshop-cms-dev-secret-key-2026-change-in-production",
)
WS_AUTH_COOKIE = "workshop_logged_in"

# Content, Theme & Plugin directories
WS_CONTENT_DIR = BASE_DIR / "ws-content"
WS_THEMES_DIR = WS_CONTENT_DIR / "themes"
WS_PLUGINS_DIR = WS_CONTENT_DIR / "plugins"
WS_UPLOADS_DIR = WS_CONTENT_DIR / "uploads"

# Default Site Settings
WS_DEFAULT_SITE_TITLE = "Workshop"
WS_DEFAULT_TAGLINE = "Crafted with Workshop CMS — Open Source in Python"
WS_DEFAULT_THEME = "workshop-studio"
WS_DEBUG = os.environ.get("WS_DEBUG", "false").lower() == "true"
