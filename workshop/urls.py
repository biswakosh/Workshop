"""
Workshop CMS URL Router (`workshop/urls.py`).
Dispatches public requests through root WordPress-equivalent Workshop modules:
`ws_index`, `ws_blog_header`, `ws_login`, `ws_signup`, `ws_activate`,
`ws_comments_post`, `ws_cron`, `ws_links_opml`, `ws_mail`, `ws_trackback`, `ws_xmlrpc`,
plus REST API (`/ws-json`, `/wp-json`) and Admin (`/ws-admin`, `/wp-admin`).
"""

import json
import mimetypes
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import quote

import ws_config
from ws_activate import handle_activate
from ws_admin.views import handle_admin_request
from ws_comments_post import handle_comments_post
from ws_cron import handle_cron
from ws_includes.auth import authenticate_rest_header, get_user_by_session
from ws_includes.db import get_option
from ws_includes.fast_cache import get_public_page_cache, set_public_page_cache
from ws_includes.formatting import esc_html
from ws_includes.query import WS_Query
from ws_includes.rest_api import handle_rest_request
from ws_includes.source_guard import (
    is_admin_console_user,
    is_protected_source_path,
    render_locked_project_response,
)
from ws_index import render_index
from ws_links_opml import handle_links_opml
from ws_login import handle_login
from ws_mail import handle_mail
from ws_signup import handle_signup
from ws_trackback import handle_trackback
from ws_xmlrpc import handle_xmlrpc

STATIC_ASSET_CACHE_HEADERS = {"Cache-Control": "public, max-age=60, must-revalidate"}


def _is_https_request(req_headers: dict[str, str] | None) -> bool:
    if not req_headers:
        return False
    if req_headers.get("x-forwarded-proto", "").lower() == "https":
        return True
    for h in ("origin", "referer"):
        if req_headers.get(h, "").startswith("https://"):
            return True
    return False


def _cookie_flags(is_https: bool, remember: bool = True) -> str:
    max_age = "Max-Age=1209600; " if remember else ""
    return (
        f"Path=/; HttpOnly; {max_age}SameSite=None; Secure; Partitioned"
        if is_https
        else f"Path=/; HttpOnly; {max_age}SameSite=Lax"
    )


def _clear_cookie_flags(is_https: bool) -> str:
    return (
        "Path=/; HttpOnly; Max-Age=0; SameSite=None; Secure; Partitioned"
        if is_https
        else "Path=/; HttpOnly; Max-Age=0; SameSite=Lax"
    )


def _extract_request_hosts(req_headers: dict[str, str]) -> set[str]:
    """Collect normalized hostnames from Host and reverse-proxy forwarded host headers."""
    import re as _re

    hosts: set[str] = set()
    for hdr in ("host", "x-forwarded-host", "x-original-host", "x-host"):
        raw = req_headers.get(hdr, "")
        for part in str(raw).split(","):
            h = part.strip().split(":")[0].lower()
            if h:
                hosts.add(h)
    fwd = req_headers.get("forwarded", "")
    if fwd:
        for m in _re.findall(r'host="?([^";,\s]+)', fwd, _re.IGNORECASE):
            h = m.split(":")[0].lower()
            if h:
                hosts.add(h)
    if "localhost" in hosts or "127.0.0.1" in hosts:
        hosts.update({"localhost", "127.0.0.1"})
    return hosts


def _is_same_origin_post(method: str, req_headers: dict[str, str], path: str) -> bool:
    """Reject cross-origin cookie-authenticated POST mutations against admin/login endpoints."""
    if method != "POST":
        return True
    if not path.startswith(("/ws-admin", "/wp-admin", "/ws-login", "/ws-signup")):
        return True
    allowed_hosts = _extract_request_hosts(req_headers)
    origin = (req_headers.get("origin") or "").strip()
    if origin and origin != "null" and allowed_hosts:
        from urllib.parse import urlparse as _urlp
        o_host = (_urlp(origin).hostname or "").lower()
        if o_host and o_host not in allowed_hosts:
            # Allow unauthenticated login/signup form POSTs behind proxies that strip X-Forwarded-Host
            if path.startswith(("/ws-login", "/ws-signup", "/wp-login.php", "/wp-signup.php")):
                referer = (req_headers.get("referer") or "").strip()
                if not referer or (_urlp(referer).hostname or "").lower() == o_host:
                    return True
            return False
    return True


def dispatch_request(
    method: str,
    path: str,
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, dict[str, Any]],
    json_body: dict[str, Any] | None,
    cookies: dict[str, str] | None = None,
    req_headers: dict[str, str] | None = None,
) -> tuple[int, str, bytes | str, dict[str, str]]:
    if cookies is None:
        cookies = {}
    if req_headers is None:
        req_headers = {}

    # Extract cookies from HTTP headers if cookies dict does not contain auth cookie
    if ws_config.WS_AUTH_COOKIE not in cookies:
        raw_cookie = req_headers.get("cookie") or cookies.get("cookie") or ""
        if raw_cookie:
            for item in raw_cookie.split(";"):
                if "=" in item:
                    ck, cv = item.strip().split("=", 1)
                    cookies[ck.strip()] = cv.strip()

    is_https = _is_https_request(req_headers)
    session_id = (
        cookies.get(ws_config.WS_AUTH_COOKIE)
        or (query.get("ws_sid") if isinstance(query.get("ws_sid"), str) else None)
        or (form.get("ws_sid") if isinstance(form.get("ws_sid"), str) else None)
        or (json_body.get("ws_sid") if isinstance(json_body, dict) and isinstance(json_body.get("ws_sid"), str) else None)
        or (req_headers.get("x-ws-session") or "").strip()
        or None
    )
    try:
        current_user = get_user_by_session(session_id)
    except Exception:
        current_user = None
    if current_user and session_id:
        current_user["_session_id"] = session_id

    if not _is_same_origin_post(method, req_headers, path):
        return 403, "text/plain; charset=utf-8", "Forbidden: Cross-origin POST blocked.", {}

    # 0. Enterprise Cybersecurity & WAF Inspection
    from ws_admin.includes.class_ws_security import WorkshopSecurityEngine
    is_admin_user = bool(current_user and current_user.get("user_role") == "administrator")
    ok, err_msg = WorkshopSecurityEngine.inspect_request(
        path,
        query,
        form,
        req_headers or {},
        is_authenticated_admin=is_admin_user,
    )
    if not ok:
        return 403, "text/html; charset=utf-8", f"""
        <!DOCTYPE html>
        <html>
        <head><title>403 Forbidden - Workshop Security Shield</title></head>
        <body style="font-family:sans-serif;background:#f8fafc;color:#0f172a;text-align:center;padding:60px;">
          <div style="max-width:500px;margin:0 auto;background:#fff;border:1px solid #fecaca;border-radius:10px;padding:32px;">
            <h2 style="color:#dc2626;margin-top:0;">🛡️ Workshop WAF Security Block</h2>
            <p style="color:#475569;margin-bottom:20px;">{esc_html(err_msg)}</p>
            <p><a href="/ws-admin/" style="background:#b45309;color:#fff;padding:8px 16px;border-radius:6px;text-decoration:none;">Return to Dashboard</a></p>
          </div>
        </body>
        </html>
        """, {}

    # 1. Static files under /ws-content/ (or /wp-content/ compatibility alias)
    if path.startswith("/ws-content/") or path.startswith("/wp-content/"):
        rel = path[len("/ws-content/"):] if path.startswith("/ws-content/") else path[len("/wp-content/"):]
        if rel.endswith(".db") or rel.endswith(".db-wal") or rel.endswith(".db-shm"):
            return 403, "text/plain", b"Forbidden", {"Cache-Control": "no-store"}
        rel_low = rel.lstrip("/").lower()
        if (
            rel_low == "apps"
            or rel_low.startswith(("apps/", "cache/", "backups/"))
            or is_protected_source_path(rel)
        ):
            if not is_admin_console_user(current_user):
                return 403, "text/plain; charset=utf-8", b"Forbidden", {"Cache-Control": "no-store"}
        target = (ws_config.WS_CONTENT_DIR / rel).resolve()
        if str(target).startswith(str(ws_config.WS_CONTENT_DIR.resolve())) and target.is_file():
            ctype, _ = mimetypes.guess_type(str(target))
            return 200, ctype or "application/octet-stream", target.read_bytes(), STATIC_ASSET_CACHE_HEADERS
        if rel in ("uploads/workshop-logo.jpg", "uploads/workshop-logo.png", "uploads/workshop-logo.svg"):
            logo_file = (ws_config.BASE_DIR / "ws_admin" / "images" / "workshop-logo.png").resolve()
            if logo_file.is_file():
                return 200, "image/png", logo_file.read_bytes(), STATIC_ASSET_CACHE_HEADERS
        return 404, "text/plain", b"Asset not found", {}

    # 1b. Admin static assets (/ws-admin/css/*, /ws-admin/js/*, /ws-admin/images/* + /wp-admin/* aliases)
    for prefix in ("/ws-admin/", "/wp-admin/"):
        if path.startswith(prefix):
            rel_admin = path[len(prefix):]
            if rel_admin.startswith(("css/", "js/", "images/")):
                admin_root = (ws_config.BASE_DIR / "ws_admin").resolve()
                mapped = rel_admin.replace("wp-admin.css", "ws-admin.css").replace("wp-admin.min.css", "ws-admin.min.css")
                target = (admin_root / mapped).resolve()
                if str(target).startswith(str(admin_root)) and target.is_file():
                    ctype, _ = mimetypes.guess_type(str(target))
                    if str(target).endswith(".svg"):
                        ctype = "image/svg+xml"
                    elif str(target).endswith(".css"):
                        ctype = "text/css; charset=utf-8"
                    elif str(target).endswith(".js"):
                        ctype = "application/javascript; charset=utf-8"
                    return 200, ctype or "application/octet-stream", target.read_bytes(), STATIC_ASSET_CACHE_HEADERS
                return 404, "text/plain", b"Admin asset not found", {}

    # 1c. Core Includes static assets (/ws-includes/css/*, /ws-includes/js/*, /ws-includes/images/* + /wp-includes/* aliases)
    for prefix in ("/ws-includes/", "/wp-includes/"):
        if path.startswith(prefix):
            rel_inc = path[len(prefix):]
            if rel_inc.startswith(("css/", "js/", "images/")):
                inc_root = (ws_config.BASE_DIR / "ws_includes").resolve()
                mapped = rel_inc.replace("wp-embed", "ws-embed").replace("wp-api-fetch", "ws-api-fetch")
                target = (inc_root / mapped).resolve()
                if str(target).startswith(str(inc_root)) and target.is_file():
                    ctype, _ = mimetypes.guess_type(str(target))
                    if str(target).endswith(".svg"):
                        ctype = "image/svg+xml"
                    elif str(target).endswith(".css"):
                        ctype = "text/css; charset=utf-8"
                    elif str(target).endswith(".js"):
                        ctype = "application/javascript; charset=utf-8"
                    return 200, ctype or "application/octet-stream", target.read_bytes(), STATIC_ASSET_CACHE_HEADERS
                return 404, "text/plain", b"Includes asset not found", {}

    # 1d. Workspace public/assets (/assets/* and /public/*)
    if path.startswith("/assets/") or path.startswith("/public/"):
        pub_root = (ws_config.BASE_DIR / "public").resolve()
        if path.startswith("/public/"):
            rel_pub = path[len("/public/"):]
            target = (pub_root / rel_pub).resolve()
        else:
            rel_asset = path[len("/assets/"):]
            target = (pub_root / "assets" / rel_asset).resolve()
            if not target.is_file():
                target = (ws_config.BASE_DIR / "assets" / rel_asset).resolve()
        if target.is_file() and (str(target).startswith(str(pub_root)) or str(target).startswith(str(ws_config.BASE_DIR.resolve()))):
            ctype, _ = mimetypes.guess_type(str(target))
            return 200, ctype or "application/octet-stream", target.read_bytes(), STATIC_ASSET_CACHE_HEADERS
        return 404, "text/plain", b"Asset not found", {}

    # 2. Root documentation & license static files & favicons
    if path in ("/favicon.ico", "/favicon.png"):
        fav = (ws_config.BASE_DIR / "public" / path.lstrip("/")).resolve()
        if fav.is_file():
            return 200, "image/png" if path.endswith(".png") else "image/x-icon", fav.read_bytes(), STATIC_ASSET_CACHE_HEADERS
    if path.startswith("/docs/screenshots/"):
        docs_root = (ws_config.BASE_DIR / "docs" / "screenshots").resolve()
        rel_shot = path[len("/docs/screenshots/"):].lstrip("/")
        target = (docs_root / rel_shot).resolve()
        if target.is_file() and str(target).startswith(str(docs_root)):
            ctype, _ = mimetypes.guess_type(str(target))
            return 200, ctype or "image/jpeg", target.read_bytes(), STATIC_ASSET_CACHE_HEADERS
        return 404, "text/plain", b"Screenshot not found", {}
    if path in ("/readme.html", "/license.txt"):
        target = (ws_config.BASE_DIR / path.lstrip("/")).resolve()
        if target.is_file():
            ctype = "text/html; charset=utf-8" if path.endswith(".html") else "text/plain; charset=utf-8"
            return 200, ctype, target.read_bytes(), {}

    # 2b. Uninstalled State Detection & Automatic Redirection (WordPress-identical Behavior)
    # When deployed to cPanel public_html or fresh server, if the database is not yet installed,
    # immediately redirect all non-installer requests to the 5-Minute Installation Wizard.
    from ws_includes.db import is_site_installed
    if not is_site_installed():
        norm_admin = "/ws-admin" + path[len("/wp-admin"):] if path.startswith("/wp-admin") else path
        clean_admin = norm_admin.rstrip("/") or "/ws-admin"
        allowed_installer_routes = (
            "/ws-admin/install",
            "/ws-admin/install.php",
            "/wp-admin/install.php",
            "/ws-admin/setup-config",
            "/ws-admin/setup-config.php",
            "/wp-admin/setup-config.php",
            "/ws-admin/load-styles",
            "/ws-admin/load-styles.php",
            "/ws-admin/load-scripts",
            "/ws-admin/load-scripts.php",
        )
        if clean_admin not in allowed_installer_routes:
            return 302, "text/html", "", {"Location": "/ws-admin/install"}
        if clean_admin in ("/ws-admin/install", "/ws-admin/install.php"):
            from ws_admin.install import handle_install
            return handle_install(method, query, form, files, current_user)
        if clean_admin in ("/ws-admin/setup-config", "/ws-admin/setup-config.php"):
            from ws_admin.setup_config import handle_setup_config
            return handle_setup_config(method, query, form, files, current_user)
        if clean_admin in ("/ws-admin/load-styles", "/ws-admin/load-styles.php"):
            from ws_admin.load_styles import handle_load_styles
            return handle_load_styles(query)
        if clean_admin in ("/ws-admin/load-scripts", "/ws-admin/load-scripts.php"):
            from ws_admin.load_scripts import handle_load_scripts
            return handle_load_scripts(query)

    # 3. REST API (/ws-json/* and /wp-json/*)
    if path.startswith("/ws-json/ai/v1") or path.startswith("/wp-json/ai/v1"):
        from ws_includes.ai_studio import handle_ai_rest_api
        status, payload = handle_ai_rest_api(method, path, query, json_body or form, current_user, req_headers)
        return status, "application/json; charset=utf-8", json.dumps(payload), {}

    if path.startswith("/ws-json/app/v1") or path.startswith("/wp-json/app/v1"):
        from ws_compat.framework_bridge import handle_baas_api
        status, payload = handle_baas_api(method, path, query, json_body or form, current_user, req_headers)
        return status, "application/json; charset=utf-8", json.dumps(payload), {}

    if path.startswith("/ws-json") or path.startswith("/wp-json"):
        rest_user = current_user
        if not rest_user and req_headers:
            auth_h = req_headers.get("authorization", "")
            if auth_h:
                rest_user = authenticate_rest_header(auth_h)
        status, payload = handle_rest_request(method, path, query, json_body or form, rest_user)
        return status, "application/json; charset=utf-8", json.dumps(payload), {}

    # 3b. Mounted Multi-Framework Applications (/apps/<slug>/*)
    is_admin_console = is_admin_console_user(current_user)
    if path == "/apps" or path.startswith("/apps/"):
        if not is_admin_console:
            from ws_compat.framework_bridge import dispatch_studio_request, match_studio_domain

            matched_host_app = match_studio_domain(req_headers, query, allow_query_override=False)
            if matched_host_app is not None:
                slug = matched_host_app["slug"]
                prefix = f"/apps/{slug}/"
                if path == f"/apps/{slug}" or path.startswith(prefix):
                    subp = "/" + path[len(prefix):] if path.startswith(prefix) else "/"
                    if subp == "/" or not is_protected_source_path(subp.lstrip("/")):
                        return dispatch_studio_request(
                            slug,
                            subp,
                            method,
                            query,
                            form,
                            json_body,
                            current_user,
                            req_headers=req_headers,
                            mount_base="",
                            doc_root=str(matched_host_app.get("doc_root", "")),
                        )
            return render_locked_project_response(path, req_headers)

        if path == "/apps" or path == "/apps/":
            return 302, "text/html", "", {"Location": "/ws-admin/app-studio"}
        from ws_compat.framework_bridge import dispatch_mounted_app
        return dispatch_mounted_app(method, path, query, form, json_body, current_user, req_headers=req_headers)

    # 4. Workshop Root Modules (cron, opml, mail, trackback, xmlrpc, sitemap, robots)
    if path in ("/ws-cron", "/ws-cron.php", "/wp-cron.php"):
        return handle_cron(query)

    if path in ("/ws-links-opml", "/ws-links-opml.php", "/wp-links-opml.php"):
        return handle_links_opml()

    if path in ("/ws-mail", "/ws-mail.php", "/wp-mail.php"):
        return handle_mail()

    if path in ("/ws-trackback", "/ws-trackback.php", "/wp-trackback.php"):
        return handle_trackback(method, query, form)

    if path in ("/ws-rpc", "/xmlrpc.php"):
        return handle_xmlrpc(method, query)

    if path in ("/sitemap.xml", "/ws-sitemap.xml", "/wp-sitemap.xml"):
        s_cache_key = f"sitemap:{path}"
        cached_s = get_public_page_cache(s_cache_key)
        if cached_s is not None:
            return cached_s
        s_body = _render_sitemap_xml()
        set_public_page_cache(s_cache_key, 200, "application/xml; charset=utf-8", s_body, {}, ttl=300)
        return 200, "application/xml; charset=utf-8", s_body, {}

    if path == "/robots.txt":
        r_cache_key = "robots"
        cached_r = get_public_page_cache(r_cache_key)
        if cached_r is not None:
            return cached_r
        site_url = str(get_option("siteurl", "http://localhost:3000")).rstrip("/")
        txt = f"User-agent: *\nDisallow: /ws-admin/\nAllow: /ws-content/uploads/\nSitemap: {site_url}/sitemap.xml\n"
        set_public_page_cache(r_cache_key, 200, "text/plain; charset=utf-8", txt, {}, ttl=600)
        return 200, "text/plain; charset=utf-8", txt, {}

    # 5. Auth & Registration Root Modules (ws_activate, ws_signup, ws_login)
    if path in ("/ws-activate", "/ws-activate.php", "/wp-activate.php"):
        return handle_activate(method, query, form)

    if path in ("/ws-signup", "/ws-signup.php", "/wp-signup.php"):
        return handle_signup(method, query, form)

    if path in ("/ws-login", "/ws-login.php", "/wp-login.php"):
        return handle_login(
            method,
            query,
            form,
            session_id,
            _cookie_flags(is_https, remember=True),
            _clear_cookie_flags(is_https),
            current_user=current_user,
            session_cookie_flags=_cookie_flags(is_https, remember=False),
        )

    # 6. Admin Routes (/ws-admin* and /wp-admin*)
    if path.startswith("/ws-admin") or path.startswith("/wp-admin"):
        norm_admin = "/ws-admin" + path[len("/wp-admin"):] if path.startswith("/wp-admin") else path
        clean_admin = norm_admin.rstrip("/") or "/ws-admin"

        if clean_admin in ("/ws-admin/load-styles", "/ws-admin/load-styles.php"):
            from ws_admin.load_styles import handle_load_styles
            return handle_load_styles(query)
        if clean_admin in ("/ws-admin/load-scripts", "/ws-admin/load-scripts.php"):
            from ws_admin.load_scripts import handle_load_scripts
            return handle_load_scripts(query)
        if clean_admin in ("/ws-admin/install", "/ws-admin/install.php"):
            from ws_admin.install import handle_install
            return handle_install(method, query, form, files, current_user)
        if clean_admin in ("/ws-admin/setup-config", "/ws-admin/setup-config.php"):
            from ws_admin.setup_config import handle_setup_config
            return handle_setup_config(method, query, form, files, current_user)
        if clean_admin in ("/ws-admin/admin-ajax", "/ws-admin/admin-ajax.php"):
            from ws_admin.admin_ajax import dispatch_admin_ajax
            return dispatch_admin_ajax(query, form, json_body, current_user)
        if clean_admin in ("/ws-admin/admin-post", "/ws-admin/admin-post.php"):
            from ws_admin.admin_post import dispatch_admin_post
            return dispatch_admin_post(query, form, current_user)

        if not current_user:
            return 302, "text/html", "", {"Location": f"/ws-login?redirect_to={quote(path)}"}
        return handle_admin_request(method, path, query, form, files, current_user)

    # 7. Comment Submission (ws_comments_post)
    if path in ("/ws-comments-post", "/ws-comments-post.php", "/wp-comments-post.php"):
        return handle_comments_post(method, form)

    # 8. RSS Feed
    if path in ("/feed", "/feed/"):
        f_cache_key = f"feed:{path}"
        cached_f = get_public_page_cache(f_cache_key)
        if cached_f is not None:
            return cached_f
        f_body = _render_rss_feed()
        set_public_page_cache(f_cache_key, 200, "application/rss+xml; charset=utf-8", f_body, {}, ttl=300)
        return 200, "application/rss+xml; charset=utf-8", f_body, {}

    # 8a. Unified Domain, Subdomain & Document Root Routing (Studio + Public html)
    from ws_compat.framework_bridge import (
        dispatch_studio_request,
        match_studio_domain,
        studio_homepage_redirect_or_serve,
    )
    from ws_admin.views_public_html import (
        get_public_html_settings,
        match_domain_binding,
        public_html_path_exists,
        serve_public_html_request,
    )

    matched_studio = match_studio_domain(req_headers, query, allow_query_override=is_admin_console)
    matched_vhost = match_domain_binding(req_headers, query, allow_query_override=is_admin_console)

    # Explicit preview query overrides take top priority (Admin Console sessions only)
    if is_admin_console and (query.get("ws_pub_host") or query.get("ws_domain")):
        if matched_vhost is not None:
            return serve_public_html_request(
                path,
                method,
                query,
                form,
                req_headers,
                raw_request_path=path,
                base_subdir=str(matched_vhost.get("project", "")),
                current_user=current_user,
                doc_root=str(matched_vhost.get("doc_root", "")),
            )
    if is_admin_console and (query.get("ws_app_host") or query.get("ws_sub")):
        if matched_studio is not None:
            return dispatch_studio_request(
                matched_studio["slug"],
                path,
                method,
                query,
                form,
                json_body,
                current_user,
                req_headers=req_headers,
                mount_base="",
                doc_root=str(matched_studio.get("doc_root", "")),
            )

    # Exact external domain / subdomain bindings run BEFORE global `/` homepage rules & wildcards
    if matched_vhost is not None and matched_vhost.get("exact"):
        return serve_public_html_request(
            path,
            method,
            query,
            form,
            req_headers,
            raw_request_path=path,
            base_subdir=str(matched_vhost.get("project", "")),
            current_user=current_user,
            doc_root=str(matched_vhost.get("doc_root", "")),
        )
    if matched_studio is not None and matched_studio.get("exact"):
        return dispatch_studio_request(
            matched_studio["slug"],
            path,
            method,
            query,
            form,
            json_body,
            current_user,
            req_headers=req_headers,
            mount_base="",
            doc_root=str(matched_studio.get("doc_root", "")),
        )

    # Wildcard preview subdomains (<slug>.workshop.local / <folder>.workshop.local)
    if matched_studio is not None:
        return dispatch_studio_request(
            matched_studio["slug"],
            path,
            method,
            query,
            form,
            json_body,
            current_user,
            req_headers=req_headers,
            mount_base="",
            doc_root=str(matched_studio.get("doc_root", "")),
        )
    if matched_vhost is not None:
        return serve_public_html_request(
            path,
            method,
            query,
            form,
            req_headers,
            raw_request_path=path,
            base_subdir=str(matched_vhost.get("project", "")),
            current_user=current_user,
            doc_root=str(matched_vhost.get("doc_root", "")),
        )

    # 8b. Global `/` Homepage Routing & Protected Prefix Mounts
    if (
        path == "/public_html"
        or path.startswith("/public_html/")
        or path == "/public-html"
        or path.startswith("/public-html/")
    ):
        if not is_admin_console:
            return render_locked_project_response(path, req_headers)

    homepage_studio = studio_homepage_redirect_or_serve(
        path,
        method,
        query,
        form,
        json_body,
        current_user,
        req_headers=req_headers,
    )
    if homepage_studio is not None:
        return homepage_studio

    pub_cfg = get_public_html_settings()
    pub_mode = pub_cfg.get("serving_mode", "hybrid")
    pub_mount = pub_cfg.get("mount_prefix", "/public_html")
    pub_project = pub_cfg.get("default_project", "")

    # Authenticated Admin direct access to /public_html/* or /public-html/*
    if is_admin_console and (
        path == "/public_html"
        or path.startswith("/public_html/")
        or path == "/public-html"
        or path.startswith("/public-html/")
    ):
        prefix_used = "/public-html" if (path == "/public-html" or path.startswith("/public-html/")) else "/public_html"
        sub_p = path[len(prefix_used):] or "/"
        base_sub = pub_project if (pub_mode == "project_root" and pub_mount in ("/public_html", "/public-html") and pub_project) else ""
        return serve_public_html_request(sub_p, method, query, form, req_headers, raw_request_path=path, base_subdir=base_sub, current_user=current_user)

    # Custom Mount Prefix (e.g. /site, /web)
    if pub_mount not in ("/", "/public_html", "/public-html") and (path == pub_mount or path.startswith(pub_mount + "/")):
        sub_p = path[len(pub_mount):] or "/"
        base_sub = pub_project if (pub_mode == "project_root" and pub_project) else ""
        return serve_public_html_request(sub_p, method, query, form, req_headers, raw_request_path=path, base_subdir=base_sub, current_user=current_user)

    # Primary Domain Root or Project Bound to Root (/)
    if pub_mode == "primary_root":
        return serve_public_html_request(path, method, query, form, req_headers, raw_request_path=path, current_user=current_user)

    if pub_mode == "project_root" and pub_mount == "/" and pub_project:
        return serve_public_html_request(path, method, query, form, req_headers, raw_request_path=path, base_subdir=pub_project, current_user=current_user)

    # Direct Clean Root Fallback in Hybrid mode (Admin Console preview only; public uses bound domain/subdomain)
    if is_admin_console and pub_mode == "hybrid" and pub_cfg.get("direct_root_access", True) and path != "/":
        if public_html_path_exists(path):
            return serve_public_html_request(path, method, query, form, req_headers, raw_request_path=path, current_user=current_user)

    # 9. Frontend Content Routing (ws_index -> ws_blog_header)
    if method == "GET" and current_user is None and not query.get("preview") and not query.get("ws_theme_preview"):
        page_cache_key = f"page:{(req_headers.get('host') or '').lower()}:{path}:{sorted(query.items())}"
        cached_page = get_public_page_cache(page_cache_key)
        if cached_page is not None:
            return cached_page
        res = render_index(path, query, current_user)
        if res[0] == 200:
            set_public_page_cache(page_cache_key, res[0], res[1], res[2], res[3], ttl=60)
        return res
    return render_index(path, query, current_user)


def _render_rss_feed() -> str:
    site_title = str(get_option("blogname", "Workshop"))
    site_desc = str(get_option("blogdescription", ""))
    site_url = str(get_option("siteurl", "http://localhost:3000"))
    q = WS_Query(post_type="post", posts_per_page=10)
    rss = ET.Element("rss", {"version": "2.0"})
    ch = ET.SubElement(rss, "channel")
    ET.SubElement(ch, "title").text = site_title
    ET.SubElement(ch, "link").text = site_url
    ET.SubElement(ch, "description").text = site_desc
    ET.SubElement(ch, "generator").text = f"Workshop CMS {ws_config.WS_VERSION}"
    for po in q.posts:
        it = ET.SubElement(ch, "item")
        ET.SubElement(it, "title").text = po["post_title"]
        ET.SubElement(it, "link").text = f"{site_url}{po['permalink']}"
        ET.SubElement(it, "description").text = po["excerpt_rendered"]
        ET.SubElement(it, "pubDate").text = po["post_date"]
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(rss, encoding="unicode")


def _render_sitemap_xml() -> str:
    site_url = str(get_option("siteurl", "http://localhost:3000")).rstrip("/")
    urlset = ET.Element("urlset", {"xmlns": "http://www.sitemaps.org/schemas/sitemap/0.9"})
    u_home = ET.SubElement(urlset, "url")
    ET.SubElement(u_home, "loc").text = f"{site_url}/"
    for ptype in ("post", "page"):
        for po in WS_Query(post_type=ptype, posts_per_page=100).posts:
            u = ET.SubElement(urlset, "url")
            ET.SubElement(u, "loc").text = f"{site_url}{po['permalink']}"
            ET.SubElement(u, "lastmod").text = (po.get("post_modified") or "")[:10]
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(urlset, encoding="unicode")
