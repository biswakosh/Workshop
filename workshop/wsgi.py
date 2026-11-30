"""
WSGI config for Workshop CMS (`workshop/wsgi.py`).
"""

from workshop.server import boot_workshop
from workshop.urls import dispatch_request

boot_workshop()


def application(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")
    status, ctype, body, headers = dispatch_request(method, path, {}, {}, {}, None, {})
    body_bytes = body.encode("utf-8") if isinstance(body, str) else body
    resp_headers = [("Content-Type", ctype), ("Content-Length", str(len(body_bytes)))] + list(headers.items())
    start_response(f"{status} OK", resp_headers)
    return [body_bytes]
