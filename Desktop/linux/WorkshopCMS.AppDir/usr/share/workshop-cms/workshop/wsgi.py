"""
WSGI config for Workshop CMS (`workshop/wsgi.py`).
PEP 3333 compliant WSGI application callable for Phusion Passenger, Gunicorn, uWSGI, and mod_wsgi.
"""

import http.client
import json
import os
import sys
import urllib.parse
from typing import Any

from workshop.server import boot_workshop
from workshop.urls import dispatch_request

boot_workshop()

STATUS_PHRASES: dict[int, str] = {
    200: "200 OK",
    201: "201 Created",
    202: "202 Accepted",
    204: "204 No Content",
    301: "301 Moved Permanently",
    302: "302 Found",
    303: "303 See Other",
    304: "304 Not Modified",
    307: "307 Temporary Redirect",
    308: "308 Permanent Redirect",
    400: "400 Bad Request",
    401: "401 Unauthorized",
    403: "403 Forbidden",
    404: "404 Not Found",
    405: "405 Method Not Allowed",
    409: "409 Conflict",
    500: "500 Internal Server Error",
    502: "502 Bad Gateway",
    503: "503 Service Unavailable",
}


def _parse_multipart(body: bytes, boundary: str) -> tuple[dict[str, Any], dict[str, Any]]:
    form: dict[str, Any] = {}
    files: dict[str, Any] = {}
    boundary_bytes = boundary.encode("latin-1")
    parts = body.split(b"--" + boundary_bytes)
    for part in parts:
        if not part or part == b"--\r\n" or part == b"--":
            continue
        if b"\r\n\r\n" not in part:
            continue
        raw_headers, content = part.split(b"\r\n\r\n", 1)
        if content.endswith(b"\r\n"):
            content = content[:-2]

        headers_str = raw_headers.decode("latin-1", errors="replace")
        disp_line = ""
        for line in headers_str.split("\r\n"):
            if line.lower().startswith("content-disposition:"):
                disp_line = line
                break

        if not disp_line:
            continue

        name = ""
        filename = ""
        for param in disp_line.split(";"):
            param = param.strip()
            if param.lower().startswith("name="):
                name = param[5:].strip('"\'')
            elif param.lower().startswith("filename="):
                filename = param[9:].strip('"\'')

        if not name:
            continue

        if filename:
            clean_fname = os.path.basename(filename.replace("\\", "/"))
            entry = {
                "filename": clean_fname,
                "data": content,
                "content": content,
                "size": len(content),
            }
            if name in files:
                existing = files[name]
                multi = existing.setdefault("_multiple", [dict(existing)])
                multi.append(entry)
            else:
                files[name] = entry
        else:
            try:
                form[name] = content.decode("utf-8")
            except Exception:
                form[name] = content.decode("latin-1", errors="replace")
    return form, files


def application(environ: dict[str, Any], start_response: Any) -> list[bytes]:
    """PEP 3333 WSGI Entry Point."""
    method = str(environ.get("REQUEST_METHOD", "GET")).upper()
    path = str(environ.get("PATH_INFO", "/") or "/")
    query_string = str(environ.get("QUERY_STRING", ""))

    # 1. Parse Query Parameters
    query: dict[str, str] = {}
    if query_string:
        parsed_q = urllib.parse.parse_qs(query_string, keep_blank_values=True)
        query = {k: v[0] if len(v) == 1 else v[-1] for k, v in parsed_q.items()}

    # 2. Extract Request Headers and Cookies
    req_headers: dict[str, str] = {}
    cookies: dict[str, str] = {}
    for k, v in environ.items():
        if k.startswith("HTTP_"):
            header_name = k[5:].replace("_", "-").lower()
            req_headers[header_name] = str(v)
            if header_name == "cookie":
                for item in str(v).split(";"):
                    if "=" in item:
                        ck, cv = item.strip().split("=", 1)
                        cookies[ck.strip()] = cv.strip()
        elif k in ("CONTENT_TYPE", "CONTENT_LENGTH"):
            header_name = k.replace("_", "-").lower()
            req_headers[header_name] = str(v)

    # 3. Read Body & Parse Form / JSON / Files
    form: dict[str, Any] = {}
    files: dict[str, Any] = {}
    json_body: Any = None

    try:
        content_length = int(environ.get("CONTENT_LENGTH", 0) or 0)
    except (ValueError, TypeError):
        content_length = 0

    content_type = str(environ.get("CONTENT_TYPE", ""))
    raw_body = b""
    if content_length > 0 and "wsgi.input" in environ:
        try:
            raw_body = environ["wsgi.input"].read(content_length)
        except Exception:
            raw_body = b""

    if raw_body:
        if "application/json" in content_type:
            try:
                json_body = json.loads(raw_body.decode("utf-8"))
            except Exception:
                json_body = None
        elif "multipart/form-data" in content_type:
            boundary = ""
            for param in content_type.split(";"):
                param = param.strip()
                if param.lower().startswith("boundary="):
                    boundary = param[9:].strip('"\'')
                    break
            if boundary:
                form, files = _parse_multipart(raw_body, boundary)
        else:
            try:
                decoded_str = raw_body.decode("utf-8")
                parsed_form = urllib.parse.parse_qs(decoded_str, keep_blank_values=True)
                form = {k: v[0] if len(v) == 1 else v[-1] for k, v in parsed_form.items()}
            except Exception:
                pass

    # 4. Dispatch Request
    status_code, ctype, body, resp_headers_dict = dispatch_request(
        method, path, query, form, files, json_body, cookies, req_headers
    )

    # 5. Format Response
    body_bytes = body.encode("utf-8") if isinstance(body, str) else body
    status_line = STATUS_PHRASES.get(status_code, f"{status_code} Status")

    response_headers = [
        ("Content-Type", ctype),
        ("Content-Length", str(len(body_bytes))),
    ]
    for hk, hv in resp_headers_dict.items():
        response_headers.append((str(hk), str(hv)))

    start_response(status_line, response_headers)
    return [body_bytes]

