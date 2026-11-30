"""
Workshop Default Constants (`ws_includes/default_constants.py`).
Python equivalent of WordPress `wp-includes/default-constants.php`.
"""

from pathlib import Path
import ws_config

# Core path and URL constants
ABSPATH = str(ws_config.BASE_DIR)
WPINC = "ws_includes"
WSINC = "ws_includes"

WS_CONTENT_DIR = str(ws_config.WS_CONTENT_DIR)
WS_PLUGIN_DIR = str(ws_config.WS_PLUGINS_DIR)
WS_THEME_DIR = str(ws_config.WS_THEMES_DIR)
WS_UPLOAD_DIR = str(ws_config.WS_UPLOADS_DIR)

WP_CONTENT_DIR = WS_CONTENT_DIR
WP_PLUGIN_DIR = WS_PLUGIN_DIR

# Operational parameters
WS_MEMORY_LIMIT = "256M"
WS_MAX_MEMORY_LIMIT = "512M"
AUTOSAVE_INTERVAL = 60
EMPTY_TRASH_DAYS = 30
WS_POST_REVISIONS = True

# Cookies
AUTH_COOKIE = ws_config.WS_AUTH_COOKIE
SECURE_AUTH_COOKIE = ws_config.WS_AUTH_COOKIE + "_sec"
LOGGED_IN_COOKIE = ws_config.WS_AUTH_COOKIE + "_logged_in"
