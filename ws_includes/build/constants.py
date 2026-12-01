"""
Workshop Build Constants (`ws_includes/build/constants.py`).
Python equivalent of `wp-includes/build/constants.php`.
"""

from ws_includes.version import ws_version


BUILD_CONSTANTS = {
    "version": ws_version,
    "build_url": "/ws-includes/build/",
}
