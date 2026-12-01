"""
Workshop Script & Style Loader (`ws_includes/script_loader.py`).
Python equivalent of `wp-includes/script-loader.php`.
"""

from ws_includes.assets import CORE_SCRIPT_PACKAGES
from ws_includes.hooks import ws_enqueue_script, ws_enqueue_style


def ws_register_default_scripts() -> None:
    for handle, info in CORE_SCRIPT_PACKAGES.items():
        ws_enqueue_script(handle, str(info["src"]), deps=list(info.get("dependencies", [])), in_footer=True)


def ws_register_default_styles() -> None:
    ws_enqueue_style("ws-block-library", "/ws-includes/css/dist/block-library/style.css")
    ws_enqueue_style("dashicons", "/ws-includes/css/dashicons.css")
