"""
Workshop CMS Sample Configuration (`ws_config_sample.py`).
Python equivalent of WordPress `wp-config-sample.php`.

Copy this file to `ws_config.py` and adjust your database path,
table prefix, and authentication keys before deploying to production.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

WS_VERSION = "1.0.0"
WS_COMPAT_WP_VERSION = "6.7"

# ** Database settings - SQLite by default ** #
WS_DB_NAME = os.environ.get("WS_DB_NAME", "workshop.db")
WS_DB_PATH = os.environ.get("WS_DB_PATH", str(BASE_DIR / "ws-content" / WS_DB_NAME))
WS_DB_CHARSET = "utf8mb4"

# Workshop database table prefix (only numbers, letters, and underscores)
WS_TABLE_PREFIX = os.environ.get("WS_TABLE_PREFIX", "ws_")

# ** Authentication unique keys and salts ** #
WS_AUTH_KEY = os.environ.get("WS_AUTH_KEY", "put-your-unique-phrase-here")
WS_SECURE_AUTH_KEY = os.environ.get("WS_SECURE_AUTH_KEY", "put-your-unique-phrase-here")
WS_LOGGED_IN_KEY = os.environ.get("WS_LOGGED_IN_KEY", "put-your-unique-phrase-here")
WS_NONCE_KEY = os.environ.get("WS_NONCE_KEY", "put-your-unique-phrase-here")
WS_SECRET_KEY = os.environ.get("WS_SECRET_KEY", WS_AUTH_KEY)
WS_AUTH_COOKIE = "workshop_logged_in"

# ** Content, Theme & Plugin directories ** #
WS_CONTENT_DIR = BASE_DIR / "ws-content"
WS_THEMES_DIR = WS_CONTENT_DIR / "themes"
WS_PLUGINS_DIR = WS_CONTENT_DIR / "plugins"
WS_UPLOADS_DIR = WS_CONTENT_DIR / "uploads"

# ** Default Site Settings ** #
WS_DEFAULT_SITE_TITLE = "Workshop"
WS_DEFAULT_TAGLINE = "Crafted with Workshop CMS — Open Source in Python"
WS_DEFAULT_THEME = "workshop-studio"

# ** Developer Debug Mode ** #
WS_DEBUG = os.environ.get("WS_DEBUG", "false").lower() == "true"
WS_DEBUG_LOG = os.environ.get("WS_DEBUG_LOG", "false").lower() == "true"
