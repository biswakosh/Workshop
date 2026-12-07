"""
Workshop Settings & Bootstrapper (`ws_settings.py`).
Python equivalent of WordPress `wp-settings.php`.

Used to set up and fix common variables and include the Workshop procedural
and class library (`ws_includes`, `ws_compat`).
"""

import os
from pathlib import Path
import ws_config

# Version & directory constants (mirroring wp-settings.php)
WS_INC = "ws_includes"
WS_ADMIN_DIR = "ws_admin"
WS_COMPAT_DIR = "ws_compat"
ABSPATH = Path(__file__).resolve().parent

_bootstrapped = False


def bootstrap_workshop(force: bool = False) -> None:
    """Initialize Workshop CMS core subsystems, database, seed data, and plugins."""
    global _bootstrapped
    if _bootstrapped and not force:
        return

    from ws_includes.db import init_schema, get_option, is_site_installed
    from ws_includes.seed import seed_initial_data
    from ws_includes.hooks import do_action
    from ws_compat.plugin_engine import load_active_plugins

    # Ensure core content folders exist
    ws_config.WS_CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    ws_config.WS_THEMES_DIR.mkdir(parents=True, exist_ok=True)
    ws_config.WS_PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
    ws_config.WS_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    # Initialize relational database tables if DB is already configured
    try:
        init_schema()
        if not is_site_installed():
            seed_initial_data(
                admin_login="admin",
                admin_password=os.environ.get("WS_INITIAL_ADMIN_PASSWORD", "Workshop@2026!"),
                admin_email="admin@workshop-cms.org",
            )
    except Exception:
        pass

    # Load active Workshop Python & WordPress PHP plugins
    load_active_plugins()
    do_action("plugins_loaded")

    # Theme setup hook
    active_theme = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    do_action("setup_theme", active_theme)
    do_action("after_setup_theme", active_theme)

    # Core initialized hook
    do_action("ws_loaded")
    _bootstrapped = True
