"""
Workshop Block Theme Template Canvas (`ws_includes/template_canvas.py`).
Python equivalent of `wp-includes/template-canvas.php`.
"""

from ws_includes.general_template import get_bloginfo, wp_footer, wp_head


def render_template_canvas(template_html: str, title: str = "") -> str:
    """Wrap rendered block template content in a complete HTML5 document shell."""
    site_title = title or get_bloginfo("name")
    return (
        "<!doctype html>\n"
        "<html lang=\"en\">\n"
        "<head>\n"
        "  <meta charset=\"utf-8\" />\n"
        "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />\n"
        f"  <title>{site_title}</title>\n"
        f"  {wp_head()}\n"
        "</head>\n"
        "<body class=\"ws-block-theme\">\n"
        f"<div class=\"ws-site-blocks\">{template_html}</div>\n"
        f"{wp_footer()}\n"
        "</body>\n"
        "</html>"
    )
