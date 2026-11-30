"""
Workshop Block Template Utils (`ws_includes/block_template_utils.py`).
Python equivalent of WordPress `wp-includes/block-template-utils.php`.
"""

from pathlib import Path
from typing import Any, Optional
import ws_config
from ws_includes.db import get_option


def get_block_template(template_id: str, template_type: str = "wp_template") -> Optional[dict[str, Any]]:
    """Retrieve a block template or template part by ID."""
    active_theme = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    theme_dir = ws_config.WS_THEMES_DIR / active_theme
    folder = "parts" if template_type == "wp_template_part" else "templates"
    path = theme_dir / folder / f"{template_id}.html"
    if path.is_file():
        return {
            "id": f"{active_theme}//{template_id}",
            "theme": active_theme,
            "slug": template_id,
            "type": template_type,
            "content": path.read_text(encoding="utf-8", errors="ignore"),
        }
    return None


def get_block_templates(query: dict[str, Any] | None = None, template_type: str = "wp_template") -> list[dict[str, Any]]:
    """Retrieve block templates or parts from the active theme."""
    active_theme = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    theme_dir = ws_config.WS_THEMES_DIR / active_theme
    folder = "parts" if template_type == "wp_template_part" else "templates"
    target_dir = theme_dir / folder
    results = []
    if target_dir.is_dir():
        for f in sorted(target_dir.glob("*.html")):
            slug = f.stem
            results.append({
                "id": f"{active_theme}//{slug}",
                "theme": active_theme,
                "slug": slug,
                "type": template_type,
                "content": f.read_text(encoding="utf-8", errors="ignore"),
            })
    return results
