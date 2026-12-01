"""
Workshop Robots Meta Template (`ws_includes/robots_template.py`).
Python equivalent of `wp-includes/robots-template.php`.
"""

from ws_includes.embed import wp_robots


def ws_robots_noindex(robots: dict[str, bool | str]) -> dict[str, bool | str]:
    out = dict(robots)
    out["noindex"] = True
    return out


wp_robots_noindex = ws_robots_noindex
__all__ = ["wp_robots", "ws_robots_noindex", "wp_robots_noindex"]
