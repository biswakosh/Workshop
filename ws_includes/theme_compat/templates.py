"""
Workshop Theme Compatibility Fallbacks (`ws_includes/theme_compat/templates.py`).
Python equivalent of `wp-includes/theme-compat/`.
"""

from ws_includes.db import get_option
from ws_includes.formatting import esc_html


def render_fallback_header(title: str = "") -> str:
    blogname = str(get_option("blogname", "Workshop"))
    desc = str(get_option("blogdescription", ""))
    return f"""<!DOCTYPE html>
<html lang="en-US">
<head>
  <meta charset="UTF-8" />
  <title>{esc_html(title or blogname)}</title>
  <link rel="stylesheet" href="/ws-includes/css/dist/block-library/style.css" />
</head>
<body>
  <header style="padding:20px;border-bottom:1px solid #e2e8f0;">
    <h1><a href="/" style="text-decoration:none;color:#0f172a;">{esc_html(blogname)}</a></h1>
    <p>{esc_html(desc)}</p>
  </header>
"""


def render_fallback_footer() -> str:
    blogname = str(get_option("blogname", "Workshop"))
    return f"""
  <footer style="padding:20px;border-top:1px solid #e2e8f0;margin-top:40px;font-size:13px;color:#64748b;">
    Proudly powered by Workshop CMS · {esc_html(blogname)}
  </footer>
</body>
</html>"""
