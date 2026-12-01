"""
Workshop Template Loader (`ws_includes/template_loader.py`).
Python equivalent of `wp-includes/template-loader.php`.
"""

from ws_includes.hooks import apply_filters, do_action
from ws_includes.template import get_index_template, locate_template


def load_template_for_request(template_candidates: list[str] | None = None) -> str:
    """Resolve the active template file path for the current request."""
    do_action("template_redirect")
    template = locate_template(template_candidates or ["index.php"]) or get_index_template()
    return str(apply_filters("template_include", template))
