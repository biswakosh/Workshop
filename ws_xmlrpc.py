"""
Workshop XML-RPC & RSD Support (`ws_xmlrpc.py`).
Python equivalent of WordPress `xmlrpc.php`.

Provides Really Simple Discovery (RSD) metadata and standard XML-RPC introspection.
"""

from ws_includes.db import get_option
from ws_includes.formatting import esc_html


def handle_xmlrpc(method: str, query: dict[str, str]) -> tuple[int, str, str, dict[str, str]]:
    site_url = str(get_option("siteurl", "http://localhost:3000")).rstrip("/")

    if query.get("rsd") is not None or method == "GET":
        rsd = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rsd version="1.0" xmlns="http://archipelago.phrasewise.com/rsd">\n'
            "  <service>\n"
            "    <engineName>Workshop CMS</engineName>\n"
            "    <engineLink>https://workshop-cms.org/</engineLink>\n"
            f"    <homePageLink>{esc_html(site_url)}/</homePageLink>\n"
            "    <apis>\n"
            f'      <api name="Workshop" blogID="1" preferred="true" apiLink="{esc_html(site_url)}/ws-rpc" />\n'
            f'      <api name="Workshop REST" blogID="1" preferred="false" apiLink="{esc_html(site_url)}/ws-json/ws/v2/" />\n'
            "    </apis>\n"
            "  </service>\n"
            "</rsd>"
        )
        return 200, "application/xml; charset=utf-8", rsd, {}

    resp = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<methodResponse><params><param><value><array><data>"
        "<value><string>ws.getPosts</string></value>"
        "<value><string>ws.newPost</string></value>"
        "<value><string>ws.getUsersBlogs</string></value>"
        "<value><string>pingback.ping</string></value>"
        "</data></array></value></param></params></methodResponse>"
    )
    return 200, "text/xml; charset=utf-8", resp, {}
