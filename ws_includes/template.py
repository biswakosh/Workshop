"""
Workshop Template Hierarchy & Loader (`ws_includes/template.py`).
Python equivalent of `wp-includes/template.php` and `wp-includes/template-loader.php`.
"""

from pathlib import Path
from typing import Any
import ws_config
from ws_includes.db import get_option


def locate_template(template_names: list[str] | str) -> str:
    """Retrieve the name of the highest priority template file that exists."""
    names = [template_names] if isinstance(template_names, str) else template_names
    slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    theme_dir = ws_config.WS_THEMES_DIR / slug
    for name in names:
        p = theme_dir / name
        if p.is_file():
            return str(p)
    return ""


def get_query_template(template_type: str, templates: list[str] | None = None) -> str:
    candidates = templates or [f"{template_type}.html", f"{template_type}.php", f"templates/{template_type}.html"]
    return locate_template(candidates)


def get_index_template() -> str:
    return get_query_template("index", ["templates/index.html", "index.php", "index.html"])
