"""
Workshop CMS HTTP Server & Request Parser (`workshop/server.py`).
Multi-threaded HTTP/1.1 server supporting multipart file uploads, cookies, forms, and JSON.
"""

import gzip
import hashlib
import json
import os
import re
import select
import socket
import sys
import time
from email.parser import BytesParser
from email.policy import default as email_policy
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from workshop.urls import dispatch_request
from ws_compat.public_html_runtime import (
    ensure_autostart_public_html_services,
    resolve_ws_proxy_target,
    stop_all_managed_services,
)
from ws_load import load_workshop

COMPRESSIBLE_MIMES = (
    "text/",
    "application/json",
    "application/javascript",
    "application/x-javascript",
    "application/xml",
    "application/rss+xml",
    "application/atom+xml",
    "image/svg+xml",
    "application/wasm",
)


def boot_workshop() -> None:
    """Initialize Workshop CMS via ws_load -> ws_settings."""
    load_workshop()


def _parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    form: dict[str, Any] = {}
    files: dict[str, dict[str, Any]] = {}
    raw_msg = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
    msg = BytesParser(policy=email_policy).parsebytes(raw_msg)
    if not msg.is_multipart():
        return form, files

    for part in msg.iter_parts():
        disp = part.get("Content-Disposition", "")
        name_m = re.search(r'name="([^"]+)"', disp)
        if not name_m:
            continue
        field_name = name_m.group(1)
        filename_m = re.search(r'filename="([^"]*)"', disp)
        payload = part.get_payload(decode=True) or b""
        if filename_m and filename_m.group(1):
            entry = {
                "filename": os.path.basename(filename_m.group(1).replace("\\", "/")),
                "content_type": part.get_content_type(),
                "data": payload,
                "content": payload,
                "size": len(payload),
            }
            if field_name in files:
                existing = files[field_name]
                multi = existing.setdefault("_multiple", [dict(existing)])
                multi.append(entry)
            else:
                files[field_name] = entry
        else:
            val = payload.decode("utf-8", errors="replace")
            if field_name in form:
                if isinstance(form[field_name], list):
                    form[field_name].append(val)
                else:
                    form[field_name] = [form[field_name], val]
            else:
                form[field_name] = val
    return form, files


class WorkshopHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class WorkshopHTTPHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def address_string(self) -> str:
        # Return numeric client IP directly to avoid slow reverse DNS lookups on Windows/LAN.
        return str(self.client_address[0])

    def log_message(self, format: str, *args: Any) -> None:
        if sys.stdout is None:
            return
        try:
            print(f"[Workshop] {self.address_string()} - {format % args}", flush=True)
        except Exception:
            pass

    def _tunnel_websocket(self, target_host: str, target_port: int, upstream_path: str, raw_query: str) -> None:
        upstream_uri = upstream_path + (f"?{raw_query}" if raw_query else "")
        try:
            upstream = socket.create_connection((target_host, target_port), timeout=10)
        except OSError as exc:
            self.send_error(502, f"WebSocket upstream unreachable: {exc}")
            return

        try:
            lines = [f"GET {upstream_uri} HTTP/1.1"]
            for k, v in self.headers.items():
                lines.append(f"{k}: {v}")
            handshake = ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1", errors="ignore")
            upstream.sendall(handshake)
            upstream.settimeout(None)
            self.connection.settimeout(None)
            self.close_connection = True

            sockets = [self.connection, upstream]
            while True:
                readable, _, exceptional = select.select(sockets, [], sockets, 60.0)
                if exceptional:
                    break
                if not readable:
                    continue
                for sock in readable:
                    data = sock.recv(65536)
                    if not data:
                        return
                    dst = upstream if sock is self.connection else self.connection
                    dst.sendall(data)
        except OSError:
            pass
        finally:
            try:
                upstream.close()
            except Exception:
                pass

    def _handle(self, method: str) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        qs = parse_qs(parsed.query, keep_blank_values=True)
        query = {k: v[0] if len(v) == 1 else v for k, v in qs.items()}
        req_headers = {k.lower(): v for k, v in self.headers.items()}

        if method == "GET" and req_headers.get("upgrade", "").lower() == "websocket":
            ws_target = resolve_ws_proxy_target(path, query, req_headers)
            if ws_target is not None:
                t_host, t_port, t_path = ws_target
                self._tunnel_websocket(t_host, t_port, t_path, parsed.query)
                return

        cookies: dict[str, str] = {}
        if "Cookie" in self.headers:
            sc = SimpleCookie()
            sc.load(self.headers["Cookie"])
            cookies = {k: m.value for k, m in sc.items()}

        form: dict[str, Any] = {}
        files: dict[str, dict[str, Any]] = {}
        json_body: dict[str, Any] | None = None
        raw_body: bytes | None = None

        content_len = int(self.headers.get("Content-Length", "0") or 0)
        if content_len > 0:
            raw_body = self.rfile.read(content_len)
            ctype = self.headers.get("Content-Type", "")
            if "multipart/form-data" in ctype:
                form, files = _parse_multipart(ctype, raw_body)
            elif "application/json" in ctype:
                try:
                    json_body = json.loads(raw_body.decode("utf-8"))
                except Exception:
                    json_body = {}
            else:
                parsed_form = parse_qs(raw_body.decode("utf-8", errors="replace"), keep_blank_values=True)
                form = {k: v[0] if len(v) == 1 else v for k, v in parsed_form.items()}

        t0 = time.perf_counter()
        try:
            status, ctype_out, body_out, headers_out = dispatch_request(
                method, path, query, form, files, json_body, cookies, req_headers, raw_body=raw_body
            )
        except Exception as exc:
            if sys.stderr is not None:
                import traceback
                try:
                    traceback.print_exc()
                except Exception:
                    pass
            status = 500
            ctype_out = "text/plain; charset=utf-8"
            body_out = f"Workshop Internal Server Error: {exc}"
            headers_out = {}

        elapsed_ms = (time.perf_counter() - t0) * 1000
        headers_out.setdefault("X-Response-Time", f"{elapsed_ms:.2f}ms")
        headers_out.setdefault("X-Powered-By", "Workshop-Rocket-Engine")
        headers_out.setdefault("Connection", "keep-alive")

        body_bytes = body_out.encode("utf-8") if isinstance(body_out, str) else (body_out or b"")

        # 1. ETag & Conditional 304 Not Modified check
        if method in ("GET", "HEAD") and status == 200:
            etag = headers_out.get("ETag") or headers_out.get("etag")
            if not etag and body_bytes:
                content_sample = body_bytes[:32768] + str(len(body_bytes)).encode("ascii")
                etag = f'"{hashlib.md5(content_sample).hexdigest()}"'
                headers_out["ETag"] = etag
            inm = req_headers.get("if-none-match", "").strip()
            if etag and inm and (etag in inm or inm == "*"):
                status = 304
                body_bytes = b""

        # 2. Dynamic GZIP Compression for fast network delivery
        if status == 200 and len(body_bytes) >= 256:
            clean_ctype = ctype_out.split(";")[0].strip().lower() if ctype_out else ""
            if any(clean_ctype.startswith(pref) for pref in COMPRESSIBLE_MIMES):
                accept_enc = req_headers.get("accept-encoding", "").lower()
                if "gzip" in accept_enc:
                    try:
                        compressed = gzip.compress(body_bytes, compresslevel=6)
                        if len(compressed) < len(body_bytes):
                            body_bytes = compressed
                            headers_out["Content-Encoding"] = "gzip"
                            headers_out["Vary"] = "Accept-Encoding"
                    except Exception:
                        pass

        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype_out)
            self.send_header("Content-Length", str(len(body_bytes)))
            for hk, hv in headers_out.items():
                if hk.lower() not in ("content-type", "content-length"):
                    self.send_header(hk, hv)
            self.end_headers()
            if method != "HEAD" and body_bytes:
                self.wfile.write(body_bytes)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def do_PUT(self) -> None:
        self._handle("PUT")

    def do_PATCH(self) -> None:
        self._handle("PATCH")

    def do_DELETE(self) -> None:
        self._handle("DELETE")

    def do_OPTIONS(self) -> None:
        self._handle("OPTIONS")

    def do_HEAD(self) -> None:
        self._handle("HEAD")


def run_server(host: str = "0.0.0.0", port: int = 3000) -> None:
    boot_workshop()
    try:
        started_msgs = ensure_autostart_public_html_services(wait_ready=True)
        for msg in started_msgs:
            if sys.stdout is not None:
                print(f"[Workshop public_html] {msg}", flush=True)
    except Exception as exc:
        if sys.stderr is not None:
            print(f"[Workshop public_html] Auto-start warning: {exc}", flush=True)

    server = WorkshopHTTPServer((host, port), WorkshopHTTPHandler)
    if sys.stdout is not None:
        try:
            print(f"Workshop CMS running on http://{host}:{port} (Admin: /ws-admin/)", flush=True)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        if sys.stdout is not None:
            try:
                print("\nShutting down Workshop CMS...", flush=True)
            except Exception:
                pass
    finally:
        stop_all_managed_services()
        server.server_close()
