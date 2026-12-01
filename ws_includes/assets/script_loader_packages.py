"""
Workshop Core Asset Manifest (`ws_includes/assets/script_loader_packages.py`).
Python equivalent of WordPress `wp-includes/assets/script-loader-packages.php`.
"""

CORE_SCRIPT_PACKAGES: dict[str, dict[str, str | list[str]]] = {
    "ws-api-fetch": {
        "src": "/ws-includes/js/ws-api-fetch.js",
        "dependencies": [],
        "version": "1.0.0",
    },
    "ws-embed": {
        "src": "/ws-includes/js/ws-embed.js",
        "dependencies": [],
        "version": "1.0.0",
    },
    "jquery": {
        "src": "/ws-includes/js/jquery/jquery.js",
        "dependencies": [],
        "version": "3.7.1",
    },
}
