"""
Workshop Universal Framework Runtime & Headless BaaS Engine (`ws_compat/framework_bridge.py`).

Enables Workshop CMS to serve as a full software backend, app runtime, and publishing platform:
1. Laravel / PHP MVC Bridge: Parses `routes/web.php`, `routes/api.php`, `.env`, `composer.json`,
   and compiles Blade templates (`resources/views/*.blade.php`) in pure Python under `/apps/<slug>/...`.
2. React (Vite + JSX) & Node.js Managed Runtime: Scaffolds real `package.json`, `vite.config.js`,
   `src/App.jsx`, `server.js`, runs `npm install` / `npm run build` safely, and runs managed
   background Node.js/Vite/PHP/Python processes with reverse-proxy forwarding.
3. Python Web App Runtime: Executes pure Python `app.py` microservices under `/apps/<slug>/...`
   with direct access to Workshop `wsdb`, BaaS collections, and options.
4. Android Mobile WebApp / PWA & Demo App: Interactive Material 3 mobile experience with
   WebAPK manifest, offline service worker, BaaS API sync, and subdomain routing.
5. Subdomain, Custom Domain & Homepage Routing: Bind any Studio app to a subdomain or set
   it as the site Homepage (`/`) via direct root serving or HTTP 302 redirect.
6. Headless Backend-as-a-Service (BaaS): Dynamic custom SQL data collections (`/ws-json/app/v1/collections/<slug>`),
   SHA-256 scoped App API Keys, and SSRF-safe Webhooks.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, urlparse

import ws_config
from ws_includes.auth import authenticate_rest_header, current_user_can
from ws_includes.db import get_option, init_schema, update_option, wsdb
from ws_includes.domain_manager import (
    DOMAIN_REGISTRARS,
    check_domain_dns_status,
    generate_dns_setup_guide,
    generate_verify_token,
    is_valid_hostname,
    normalize_hostname,
    normalize_registrar,
)
from ws_includes.formatting import esc_attr, esc_html, now_iso, slugify


_ALLOWED_APP_BINARIES = {"node", "npm", "npx", "python3", "python", "php", "vite", "bun"}
_BLOCKED_SHELL_TOKENS = ("|", "&", ";", ">", "<", "`", "$", "\n", "\r", "\\")
_DEMO_SEED_CHECKED = False


def apps_root() -> Path:
    root = getattr(ws_config, "WS_APPS_DIR", ws_config.WS_CONTENT_DIR / "apps")
    root.mkdir(parents=True, exist_ok=True)
    return root


def _app_logs_root() -> Path:
    d = apps_root() / ".logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ensure_tables() -> None:
    p = ws_config.WS_TABLE_PREFIX
    try:
        wsdb.get_var(f"SELECT COUNT(*) FROM {p}app_collections")
    except Exception:
        init_schema()


def _safe_app_slug(raw: str) -> str:
    slug = slugify(raw or "app")
    slug = re.sub(r"[^a-z0-9_-]", "-", slug).strip("-")
    return slug or "app"


def _safe_folder_rel(raw: str) -> str:
    s = str(raw or "").replace("\\", "/").strip().strip("/")
    if not s or "\x00" in s:
        return ""
    segs: list[str] = []
    for part in s.split("/"):
        if not part or part == ".":
            continue
        if part == ".." or part.startswith("."):
            return ""
        clean_seg = re.sub(r"[^a-z0-9_-]", "-", part.lower()).strip("-")
        if clean_seg:
            segs.append(clean_seg)
    return "/".join(segs)


def _safe_doc_root_rel(raw: str) -> str:
    s = str(raw or "").replace("\\", "/").strip().strip("/")
    if not s or s == "." or "\x00" in s:
        return ""
    segs: list[str] = []
    for part in s.split("/"):
        if not part or part == ".":
            continue
        if part == ".." or part.startswith("."):
            return ""
        clean_seg = re.sub(r"[^a-zA-Z0-9._-]", "", part)
        if clean_seg and clean_seg not in (".", ".."):
            segs.append(clean_seg)
    return "/".join(segs)


def _is_within_dir(target: Path, base: Path) -> bool:
    try:
        target.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def _normalize_domain(raw: str) -> str:
    host = normalize_hostname(raw)
    if not is_valid_hostname(host):
        return ""
    return host


def validate_webhook_url(raw_url: str) -> tuple[bool, str]:
    """Validate webhook target URL against SSRF (scheme + non-private/non-loopback host)."""
    raw_url = (raw_url or "").strip()
    try:
        parsed = urlparse(raw_url)
    except Exception:
        return False, "Invalid URL format."
    if parsed.scheme not in ("http", "https"):
        return False, "Only http:// or https:// webhook URLs are allowed."
    host = (parsed.hostname or "").lower().strip()
    if not host:
        return False, "Missing hostname in webhook URL."
    if host in ("localhost", "localhost.localdomain", "ip6-localhost"):
        return False, "Loopback webhook hosts are blocked."
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
            return False, "Private or loopback IP addresses are blocked."
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None)
            for info in infos:
                ip_str = info[4][0].split("%")[0]
                ip_obj = ipaddress.ip_address(ip_str)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                    return False, "Webhook hostname resolves to a restricted internal IP."
        except socket.gaierror:
            pass
    return True, ""


def _validate_safe_redirect_target(raw_url: str) -> tuple[bool, str]:
    val = (raw_url or "").strip()
    if not val:
        return True, ""
    if val.startswith("/") and not val.startswith("//"):
        return True, val
    try:
        parsed = urlparse(val)
    except Exception:
        return False, "Invalid redirect URL format."
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return True, val
    return False, "Redirect target must be a relative path (/apps/...) or valid http(s):// URL."


# ---------------------------------------------------------------------------
# Mounted App Registry, Subdomain & Homepage Routing
# ---------------------------------------------------------------------------

def _get_apps_meta() -> dict[str, dict[str, Any]]:
    raw = get_option("ws_mounted_apps", {})
    return raw if isinstance(raw, dict) else {}


def _save_apps_meta(meta: dict[str, dict[str, Any]]) -> None:
    update_option("ws_mounted_apps", meta)


def _resolve_app_dir(slug: str, info: dict[str, Any] | None = None) -> Path:
    root = apps_root()
    if isinstance(info, dict):
        f_rel = _safe_folder_rel(str(info.get("folder", "") or ""))
        if f_rel:
            cand = (root / f_rel).resolve()
            if _is_within_dir(cand, root):
                return cand
    clean_slug = _safe_app_slug(slug)
    return (root / clean_slug).resolve()


def _get_app_domain_records(info: dict[str, Any], default_doc_root: str = "") -> list[dict[str, Any]]:
    raw_recs = info.get("domain_records")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    if isinstance(raw_recs, list):
        for rec in raw_recs:
            if not isinstance(rec, dict):
                continue
            host = _normalize_domain(str(rec.get("host", "")))
            if not host or host in seen:
                continue
            seen.add(host)
            out.append({
                "host": host,
                "kind": "subdomain" if rec.get("kind") == "subdomain" else "domain",
                "registrar": normalize_registrar(str(rec.get("registrar", "custom"))),
                "doc_root": _safe_doc_root_rel(str(rec.get("doc_root", "") or default_doc_root)),
                "verify_token": str(rec.get("verify_token") or generate_verify_token(host)),
                "enabled": bool(rec.get("enabled", True)),
            })
    for d in (info.get("domains") or []):
        host = _normalize_domain(str(d))
        if not host or host in seen:
            continue
        seen.add(host)
        out.append({
            "host": host,
            "kind": "subdomain" if host.count(".") >= 2 and host.endswith((".workshop.local", ".localhost", ".local")) else "domain",
            "registrar": "custom",
            "doc_root": _safe_doc_root_rel(default_doc_root),
            "verify_token": generate_verify_token(host),
            "enabled": True,
        })
    return out


def _set_app_domain_records(entry: dict[str, Any], records: list[dict[str, Any]]) -> None:
    entry["domain_records"] = records
    entry["domains"] = [r["host"] for r in records if r.get("enabled", True)]


def _check_public_html_domain_conflict(host: str) -> str:
    pub_cfg = get_option("ws_public_html_settings", {})
    if isinstance(pub_cfg, dict):
        for b in (pub_cfg.get("domain_bindings") or []):
            if isinstance(b, dict) and _normalize_domain(str(b.get("host", ""))) == host:
                proj = str(b.get("project") or "root")
                return f"public_html/{proj}"
    return ""


def get_studio_routing() -> dict[str, Any]:
    raw = get_option("ws_studio_routing", {})
    cfg = raw if isinstance(raw, dict) else {}
    return {
        "homepage_app": str(cfg.get("homepage_app", "") or "").strip(),
        "homepage_action": str(cfg.get("homepage_action", "none") or "none").strip(),  # none | serve | redirect | redirect_subdomain
        "custom_redirect_url": str(cfg.get("custom_redirect_url", "") or "").strip(),
        "preview_base_domain": _normalize_domain(str(cfg.get("preview_base_domain", "workshop.local") or "workshop.local")) or "workshop.local",
    }


def save_studio_routing(
    homepage_app: str = "",
    homepage_action: str = "none",
    custom_redirect_url: str = "",
    preview_base_domain: str = "workshop.local",
) -> tuple[bool, str]:
    action = homepage_action if homepage_action in ("none", "serve", "redirect", "redirect_subdomain") else "none"
    clean_slug = _safe_app_slug(homepage_app) if homepage_app.strip() else ""
    if action != "none" and not clean_slug:
        return False, "Select a mounted Studio app to route or redirect from the homepage."
    if clean_slug:
        meta = _get_apps_meta()
        app_dir = _resolve_app_dir(clean_slug, meta.get(clean_slug))
        if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
            return False, f"Mounted app '{clean_slug}' not found."

    ok_url, clean_redirect = _validate_safe_redirect_target(custom_redirect_url)
    if not ok_url:
        return False, clean_redirect

    base_dom = _normalize_domain(preview_base_domain) or "workshop.local"
    update_option(
        "ws_studio_routing",
        {
            "homepage_app": clean_slug,
            "homepage_action": action,
            "custom_redirect_url": clean_redirect,
            "preview_base_domain": base_dom,
        },
    )
    if action != "none":
        pub_cfg = get_option("ws_public_html_settings", {})
        if isinstance(pub_cfg, dict):
            pm = pub_cfg.get("serving_mode", "hybrid")
            mp = pub_cfg.get("mount_prefix", "/public_html")
            if pm == "primary_root" or (pm == "project_root" and mp == "/"):
                pub_cfg["serving_mode"] = "hybrid"
                if mp == "/":
                    pub_cfg["mount_prefix"] = "/public_html"
                update_option("ws_public_html_settings", pub_cfg)
    if action == "none":
        return True, "Homepage routing restored to standard Workshop CMS frontend."
    return True, f"Updated Homepage routing: '/' -> {action} '{clean_slug}'."


def detect_framework(app_dir: Path) -> str:
    if (app_dir / ".android_studio_app").is_file() or (app_dir / "android" / "MainActivity.kt").is_file():
        return "android-pwa"
    if (app_dir / "artisan").exists() or (app_dir / "routes" / "web.php").exists() or (app_dir / "composer.json").exists():
        return "laravel"
    if (app_dir / "app.py").exists() or (app_dir / "main.py").exists():
        return "python"
    pkg_file = app_dir / "package.json"
    if pkg_file.is_file():
        try:
            pkg = json.loads(pkg_file.read_text(encoding="utf-8", errors="ignore"))
            deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
            if "react" in deps or "react-dom" in deps or "vite" in deps or (app_dir / "src" / "App.jsx").is_file() or (app_dir / "src" / "App.tsx").is_file():
                return "react"
            if (app_dir / "server.js").is_file() or (app_dir / "app.js").is_file() or (app_dir / "index.js").is_file():
                return "nodejs"
        except Exception:
            pass
        return "nodejs-spa"
    if (app_dir / "src" / "App.jsx").is_file() or (app_dir / "src" / "App.tsx").is_file():
        return "react"
    if (app_dir / "server.js").is_file():
        return "nodejs"
    return "spa"


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _suggested_start_cmd(app_dir: Path, framework: str) -> str:
    if (app_dir / "server.js").is_file():
        return "node server.js"
    if (app_dir / "app.js").is_file():
        return "node app.js"
    if (app_dir / "index.js").is_file() and (app_dir / "package.json").is_file():
        return "node index.js"
    if framework == "react" and (app_dir / "package.json").is_file():
        return "npm run preview"
    if framework == "laravel" and (app_dir / "public" / "index.php").is_file() and shutil.which("php"):
        return "php -S 127.0.0.1:${PORT} -t public"
    if framework == "python" and (app_dir / "server.py").is_file():
        return "python3 server.py"
    return ""


def _read_app_env(app_dir: Path) -> dict[str, str]:
    env_file = app_dir / ".env"
    env: dict[str, str] = {}
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def save_app_env(slug: str, env_text: str) -> tuple[bool, str]:
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    app_dir = _resolve_app_dir(slug, meta.get(slug))
    if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return False, "App not found."
    (app_dir / ".env").write_text(env_text, encoding="utf-8")
    return True, f"Updated .env for '{slug}'."


def list_mounted_apps() -> list[dict[str, Any]]:
    ensure_demo_android_app()
    root = apps_root()
    meta = _get_apps_meta()
    routing = get_studio_routing()

    seen_dirs: set[Path] = set()
    parent_groups: set[Path] = set()
    candidates: list[tuple[str, Path, dict[str, Any], str]] = []

    for slug, info in meta.items():
        if not isinstance(info, dict):
            continue
        app_dir = _resolve_app_dir(slug, info)
        if _is_within_dir(app_dir, root) and app_dir.is_dir():
            rel_f = app_dir.relative_to(root).as_posix()
            candidates.append((slug, app_dir, info, rel_f))
            seen_dirs.add(app_dir.resolve())
            if "/" in rel_f:
                top_group = (root / rel_f.split("/", 1)[0]).resolve()
                parent_groups.add(top_group)

    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        resolved = entry.resolve()
        if resolved in seen_dirs:
            continue
        if resolved in parent_groups and not any(
            (entry / marker).exists()
            for marker in ("index.html", "package.json", "server.js", "app.py", "artisan")
        ):
            continue
        slug = _safe_app_slug(entry.name)
        info = meta.get(slug, {})
        candidates.append((slug, resolved, info, entry.name))

    candidates.sort(key=lambda item: item[0].lower())
    apps: list[dict[str, Any]] = []
    for slug, entry, info, folder_rel in candidates:
        fw = info.get("framework") or detect_framework(entry)
        default_doc_root = _safe_doc_root_rel(str(info.get("doc_root", "") or ""))
        records = _get_app_domain_records(info, default_doc_root=default_doc_root)
        active_domains = [r["host"] for r in records if r.get("enabled", True)]
        all_domains = [r["host"] for r in records]
        primary_domain = active_domains[0] if active_domains else (all_domains[0] if all_domains else f"{slug}.{routing['preview_base_domain']}")
        pid = int(info.get("pid", 0) or 0)
        port = int(info.get("proxy_port", 0) or 0)
        running = _is_pid_running(pid)
        start_cmd = str(info.get("start_cmd") or _suggested_start_cmd(entry, fw))
        has_pkg = (entry / "package.json").is_file()
        has_dist = any((entry / d / "index.html").is_file() for d in ("dist", "build", "public"))
        homepage_role = routing["homepage_action"] if routing["homepage_app"] == slug else "none"
        apps.append(
            {
                "slug": slug,
                "folder": folder_rel,
                "doc_root": default_doc_root,
                "name": info.get("name") or slug.replace("-", " ").title(),
                "description": info.get("description", ""),
                "version": info.get("version", "1.0.0"),
                "framework": fw,
                "status": info.get("status", "active"),
                "mount_url": f"/apps/{slug}/",
                "domains": active_domains,
                "all_domains": all_domains,
                "domain_records": records,
                "primary_domain": primary_domain,
                "preview_url": f"/?ws_app_host={quote(primary_domain)}",
                "homepage_role": homepage_role,
                "created_at": info.get("created_at", ""),
                "published_at": info.get("published_at", ""),
                "env": _read_app_env(entry),
                "pid": pid if running else 0,
                "proxy_port": port,
                "running": running,
                "start_cmd": start_cmd,
                "has_package_json": has_pkg,
                "has_build_dir": has_dist,
            }
        )
    return apps


def list_all_studio_domains() -> list[dict[str, Any]]:
    apps = list_mounted_apps()
    rows: list[dict[str, Any]] = []
    for a in apps:
        for rec in a.get("domain_records") or []:
            rows.append({
                "host": rec["host"],
                "kind": rec["kind"],
                "registrar": rec["registrar"],
                "doc_root": rec["doc_root"],
                "verify_token": rec["verify_token"],
                "enabled": rec["enabled"],
                "app_slug": a["slug"],
                "app_name": a["name"],
                "folder": a["folder"],
                "app_status": a["status"],
                "preview_url": f"/?ws_app_host={quote(rec['host'])}",
            })
    return rows


def add_studio_domain(
    slug: str,
    bind_type: str = "domain",
    subdomain_prefix: str = "",
    base_domain: str = "",
    custom_domain: str = "",
    include_www: bool = False,
    registrar: str = "custom",
    doc_root: str = "",
) -> tuple[bool, str]:
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    entry = meta.get(slug)
    app_dir = _resolve_app_dir(slug, entry)
    if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return False, f"Studio project '{slug}' not found."

    if entry is None:
        entry = {
            "name": slug.replace("-", " ").title(),
            "framework": detect_framework(app_dir),
            "status": "active",
            "folder": app_dir.relative_to(apps_root()).as_posix(),
        }

    kind = "subdomain" if str(bind_type).strip() == "subdomain" else "domain"
    hosts_to_add: list[str] = []
    if kind == "subdomain":
        sub_part = normalize_hostname(subdomain_prefix)
        base_part = normalize_hostname(base_domain)
        if not sub_part or not base_part:
            return False, "Provide both a subdomain prefix (e.g. api) and a parent domain (e.g. mybrand.com)."
        full_host = f"{sub_part}.{base_part}"
        if not is_valid_hostname(full_host):
            return False, f"Invalid subdomain hostname '{full_host}'."
        hosts_to_add.append(full_host)
    else:
        dom_part = normalize_hostname(custom_domain)
        if not is_valid_hostname(dom_part):
            return False, f"Invalid domain name '{custom_domain}'. Example: app.mybrand.com"
        hosts_to_add.append(dom_part)
        if include_www and not dom_part.startswith("www.") and dom_part.count(".") <= 2:
            hosts_to_add.append(f"www.{dom_part}")

    clean_reg = normalize_registrar(registrar)
    clean_doc_root = _safe_doc_root_rel(doc_root)

    for h in hosts_to_add:
        pub_conflict = _check_public_html_domain_conflict(h)
        if pub_conflict:
            return False, f"Domain '{h}' is already mapped to {pub_conflict}. Remove it there first or use Domain Root Switch."
        for other_slug, other_info in meta.items():
            if other_slug == slug or not isinstance(other_info, dict):
                continue
            other_hosts = {r["host"] for r in _get_app_domain_records(other_info)}
            if h in other_hosts:
                return False, f"Domain '{h}' is already bound to Studio app '{other_slug}'."

    records = _get_app_domain_records(entry)
    by_host = {r["host"]: r for r in records}
    for h in hosts_to_add:
        by_host[h] = {
            "host": h,
            "kind": kind,
            "registrar": clean_reg,
            "doc_root": clean_doc_root,
            "verify_token": generate_verify_token(h),
            "enabled": True,
        }
    _set_app_domain_records(entry, list(by_host.values()))
    meta[slug] = entry
    _save_apps_meta(meta)
    reg_lbl = DOMAIN_REGISTRARS[clean_reg]["label"]
    return True, f"Connected {', '.join(hosts_to_add)} ({reg_lbl}) → Studio folder '{app_dir.relative_to(apps_root()).as_posix()}'" + (f"/{clean_doc_root}" if clean_doc_root else "") + "."


def update_studio_domain_root(host: str, target_slug: str, doc_root: str = "") -> tuple[bool, str]:
    norm = _normalize_domain(host)
    clean_target = _safe_app_slug(target_slug)
    clean_doc = _safe_doc_root_rel(doc_root)
    if not norm:
        return False, "Invalid hostname."

    meta = _get_apps_meta()
    target_entry = meta.get(clean_target)
    target_dir = _resolve_app_dir(clean_target, target_entry)
    if not _is_within_dir(target_dir, apps_root()) or not target_dir.is_dir():
        return False, f"Target Studio project '{clean_target}' not found."
    if target_entry is None:
        target_entry = {
            "name": clean_target.replace("-", " ").title(),
            "framework": detect_framework(target_dir),
            "status": "active",
            "folder": target_dir.relative_to(apps_root()).as_posix(),
        }

    found_rec: dict[str, Any] | None = None
    source_slug = ""
    for slug, info in meta.items():
        if not isinstance(info, dict):
            continue
        recs = _get_app_domain_records(info)
        kept = []
        for r in recs:
            if r["host"] == norm:
                found_rec = dict(r)
                source_slug = slug
                if slug == clean_target:
                    r["doc_root"] = clean_doc
                    kept.append(r)
            else:
                kept.append(r)
        if source_slug == slug and slug != clean_target:
            _set_app_domain_records(info, kept)
            meta[slug] = info
        elif slug == clean_target and found_rec:
            _set_app_domain_records(info, kept)
            meta[slug] = info

    if not found_rec:
        return False, f"Studio domain '{norm}' not found."

    if source_slug != clean_target:
        found_rec["doc_root"] = clean_doc
        t_recs = [r for r in _get_app_domain_records(target_entry) if r["host"] != norm]
        t_recs.append(found_rec)
        _set_app_domain_records(target_entry, t_recs)
        meta[clean_target] = target_entry

    _save_apps_meta(meta)
    folder_lbl = target_dir.relative_to(apps_root()).as_posix()
    return True, f"Updated root for '{norm}' → ws-content/apps/{folder_lbl}" + (f"/{clean_doc}" if clean_doc else "") + "."


def toggle_studio_domain(host: str) -> tuple[bool, str]:
    norm = _normalize_domain(host)
    meta = _get_apps_meta()
    for slug, info in meta.items():
        if not isinstance(info, dict):
            continue
        recs = _get_app_domain_records(info)
        changed = False
        new_state = True
        for r in recs:
            if r["host"] == norm:
                r["enabled"] = not bool(r.get("enabled", True))
                new_state = r["enabled"]
                changed = True
                break
        if changed:
            _set_app_domain_records(info, recs)
            meta[slug] = info
            _save_apps_meta(meta)
            return True, f"Domain '{norm}' on Studio app '{slug}' is now {'enabled' if new_state else 'paused'}."
    return False, f"Domain '{norm}' not found."


def delete_studio_domain(host: str) -> tuple[bool, str]:
    norm = _normalize_domain(host)
    meta = _get_apps_meta()
    for slug, info in meta.items():
        if not isinstance(info, dict):
            continue
        recs = _get_app_domain_records(info)
        kept = [r for r in recs if r["host"] != norm]
        if len(kept) != len(recs):
            _set_app_domain_records(info, kept)
            meta[slug] = info
            _save_apps_meta(meta)
            return True, f"Removed domain '{norm}' from Studio app '{slug}'."
    return False, f"Domain '{norm}' not found."


def save_app_domains(
    slug: str,
    domains_raw: str,
    description: str = "",
    version: str = "",
    doc_root: str | None = None,
) -> tuple[bool, str]:
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    entry = meta.get(slug)
    app_dir = _resolve_app_dir(slug, entry)
    if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return False, f"App '{slug}' not found."

    parsed_domains: list[str] = []
    for chunk in re.split(r"[\s,;]+", domains_raw or ""):
        norm = _normalize_domain(chunk)
        if norm and norm not in parsed_domains:
            parsed_domains.append(norm)

    for d in parsed_domains:
        pub_conflict = _check_public_html_domain_conflict(d)
        if pub_conflict:
            return False, f"Domain '{d}' is already bound to {pub_conflict}."

    # Prevent assigning the exact same hostname to two active apps
    for other_slug, other_info in meta.items():
        if other_slug == slug or not isinstance(other_info, dict):
            continue
        other_doms = {r["host"] for r in _get_app_domain_records(other_info)}
        clash = [d for d in parsed_domains if d in other_doms]
        if clash:
            return False, f"Domain '{clash[0]}' is already bound to app '{other_slug}'."

    if entry is None:
        entry = {"name": slug.replace("-", " ").title(), "framework": detect_framework(app_dir), "status": "active", "folder": app_dir.relative_to(apps_root()).as_posix()}

    if doc_root is not None:
        entry["doc_root"] = _safe_doc_root_rel(doc_root)

    existing_map = {r["host"]: r for r in _get_app_domain_records(entry)}
    new_records: list[dict[str, Any]] = []
    for d in parsed_domains:
        if d in existing_map:
            rec = existing_map[d]
            if doc_root is not None:
                rec["doc_root"] = entry.get("doc_root", "")
            new_records.append(rec)
        else:
            new_records.append({
                "host": d,
                "kind": "subdomain" if d.endswith((".workshop.local", ".localhost", ".local")) else "domain",
                "registrar": "custom",
                "doc_root": entry.get("doc_root", ""),
                "verify_token": generate_verify_token(d),
                "enabled": True,
            })

    _set_app_domain_records(entry, new_records)
    if description.strip():
        entry["description"] = description.strip()[:240]
    if version.strip():
        entry["version"] = re.sub(r"[^a-zA-Z0-9._-]", "", version.strip())[:24] or "1.0.0"
    meta[slug] = entry
    _save_apps_meta(meta)
    dom_str = ", ".join(parsed_domains) if parsed_domains else "(none)"
    return True, f"Updated domains & root config for '{slug}': {dom_str}."


def publish_app(slug: str) -> tuple[bool, str]:
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    app_dir = _resolve_app_dir(slug, meta.get(slug))
    if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return False, "App not found."
    entry = meta.get(slug, {"name": slug.replace("-", " ").title(), "framework": detect_framework(app_dir), "folder": app_dir.relative_to(apps_root()).as_posix()})
    entry["status"] = "active"
    entry["published_at"] = now_iso()
    meta[slug] = entry
    _save_apps_meta(meta)
    return True, f"Published app '{entry.get('name', slug)}' live at /apps/{slug}/."


def toggle_mounted_app(slug: str, active: bool) -> tuple[bool, str]:
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    app_dir = _resolve_app_dir(slug, meta.get(slug))
    entry = meta.get(slug, {"name": slug.replace("-", " ").title(), "framework": detect_framework(app_dir), "folder": app_dir.relative_to(apps_root()).as_posix() if app_dir.is_dir() else slug})
    entry["status"] = "active" if active else "paused"
    if active and not entry.get("published_at"):
        entry["published_at"] = now_iso()
    meta[slug] = entry
    _save_apps_meta(meta)
    return True, f"App '{slug}' is now {'active' if active else 'paused'}."


def delete_mounted_app(slug: str) -> tuple[bool, str]:
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    app_dir = _resolve_app_dir(slug, meta.get(slug))
    if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return False, "App directory not found."
    stop_app_service(slug)
    shutil.rmtree(app_dir)
    meta = _get_apps_meta()
    meta.pop(slug, None)
    _save_apps_meta(meta)
    routing = get_studio_routing()
    if routing["homepage_app"] == slug:
        save_studio_routing("", "none", "", routing["preview_base_domain"])
    return True, f"Deleted app '{slug}'."


# ---------------------------------------------------------------------------
# Safe Dependency Builder & Managed Process Supervisor (Node / React / Laravel / Python)
# ---------------------------------------------------------------------------

def _allocate_app_port(slug: str) -> int:
    meta = _get_apps_meta()
    used = {int(v.get("proxy_port", 0) or 0) for k, v in meta.items() if k != slug}
    existing = int(meta.get(slug, {}).get("proxy_port", 0) or 0)
    if 3201 <= existing <= 3999 and existing not in used:
        return existing
    for port in range(3201, 3999):
        if port not in used:
            return port
    return 3299


def _validate_start_cmd(raw_cmd: str) -> tuple[bool, list[str], str]:
    cmd_str = str(raw_cmd or "").strip()
    if not cmd_str:
        return False, [], "Specify a start command (e.g. 'node server.js' or 'npm run start')."
    for tok in _BLOCKED_SHELL_TOKENS:
        if tok in cmd_str:
            return False, [], f"Disallowed shell operator '{tok}' in start command."
    try:
        parts = shlex.split(cmd_str)
    except ValueError as exc:
        return False, [], f"Invalid command syntax: {exc}"
    if not parts:
        return False, [], "Empty start command."
    exe = os.path.basename(parts[0])
    if exe not in _ALLOWED_APP_BINARIES:
        return False, [], f"Binary '{exe}' is not permitted. Allowed: {', '.join(sorted(_ALLOWED_APP_BINARIES))}."
    resolved = shutil.which(parts[0]) or shutil.which(exe)
    if not resolved:
        return False, [], f"Runtime binary '{exe}' is not installed on this server."
    parts[0] = resolved
    return True, parts, ""


def start_app_service(slug: str, start_cmd: str = "", port: int = 0, ensure_db: bool = True) -> tuple[bool, str]:
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    app_dir = _resolve_app_dir(slug, meta.get(slug))
    if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return False, f"App '{slug}' not found."

    entry = meta.get(slug, {"name": slug.replace("-", " ").title(), "framework": detect_framework(app_dir), "status": "active", "folder": app_dir.relative_to(apps_root()).as_posix()})
    if entry.get("pid") and _is_pid_running(int(entry.get("pid", 0))):
        stop_app_service(slug)
        meta = _get_apps_meta()
        entry = meta.get(slug, entry)

    fw = entry.get("framework") or detect_framework(app_dir)
    chosen_cmd = (start_cmd or str(entry.get("start_cmd") or "") or _suggested_start_cmd(app_dir, fw)).strip()
    if not chosen_cmd:
        return False, f"No runnable server entrypoint found in '/apps/{slug}/' (e.g. server.js, package.json)."

    chosen_port = port if (3201 <= port <= 3999) else _allocate_app_port(slug)
    # Rewrite safe ${PORT} placeholder if present
    chosen_cmd_eval = chosen_cmd.replace("${PORT}", str(chosen_port))
    ok_cmd, argv, err = _validate_start_cmd(chosen_cmd_eval)
    if not ok_cmd:
        return False, err

    # Normalize vite preview/dev to bind cleanly on 127.0.0.1 and allocated port
    if os.path.basename(argv[0]) in ("npm",) and len(argv) >= 3 and argv[1] == "run" and argv[2] in ("dev", "preview"):
        if "--port" not in argv:
            argv.extend(["--", "--host", "127.0.0.1", "--port", str(chosen_port)])

    db_note = ""
    if ensure_db:
        try:
            from ws_includes.project_db import ensure_project_has_database
            ok_db, msg_db, _ = ensure_project_has_database(f"studio:{slug}")
            if ok_db and "Created SQLite database" in msg_db:
                db_note = " · Auto-created SQLite DB (app.db)"
        except Exception:
            pass

    env = dict(os.environ)
    env.update(_read_app_env(app_dir))
    env["PORT"] = str(chosen_port)
    env["HOST"] = "127.0.0.1"
    env["WORKSHOP_APP_SLUG"] = slug

    log_file = _app_logs_root() / f"{slug}.log"
    try:
        lf = open(log_file, "ab")
        lf.write(f"\n[{now_iso()}] Starting app '{slug}': {' '.join(argv)} on 127.0.0.1:{chosen_port}\n".encode("utf-8"))
        lf.flush()
        proc = subprocess.Popen(
            argv,
            cwd=str(app_dir),
            env=env,
            stdout=lf,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        time.sleep(0.35)
        if proc.poll() is not None:
            return False, f"Process exited immediately (code {proc.returncode}). Inspect app logs."
        entry["start_cmd"] = chosen_cmd
        entry["proxy_port"] = chosen_port
        entry["pid"] = proc.pid
        entry["status"] = "active"
        if not entry.get("published_at"):
            entry["published_at"] = now_iso()
        meta[slug] = entry
        _save_apps_meta(meta)
        return True, f"Started '{slug}' service (PID {proc.pid}) on internal port {chosen_port}.{db_note}"
    except Exception as exc:
        return False, f"Failed to start service: {exc}"


def stop_app_service(slug: str) -> tuple[bool, str]:
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    entry = meta.get(slug)
    if not entry:
        return False, f"App '{slug}' metadata not found."
    pid = int(entry.get("pid", 0) or 0)
    if pid and _is_pid_running(pid):
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
        except Exception:
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception:
                pass
        time.sleep(0.2)
    entry["pid"] = 0
    meta[slug] = entry
    _save_apps_meta(meta)
    return True, f"Stopped runtime process for '{slug}'."


def read_app_service_log(slug: str, tail_bytes: int = 6000) -> str:
    slug = _safe_app_slug(slug)
    log_file = (_app_logs_root() / f"{slug}.log").resolve()
    if not _is_within_dir(log_file, _app_logs_root()) or not log_file.is_file():
        return ""
    data = log_file.read_bytes()
    return data[-tail_bytes:].decode("utf-8", errors="replace")


def run_app_build_task(slug: str, task_kind: str) -> tuple[bool, str, str]:
    """Run safe package install/build inside an app directory without shell=True."""
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta()
    app_dir = _resolve_app_dir(slug, meta.get(slug))
    if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return False, f"App '{slug}' not found.", ""

    cmds: list[list[str]] = []
    if task_kind in ("npm_install", "npm_all"):
        if not shutil.which("npm"):
            return False, "npm is not installed on this server.", ""
        if not (app_dir / "package.json").is_file():
            return False, "package.json not found in this project.", ""
        cmds.append(["npm", "install", "--no-audit", "--no-fund"])
    if task_kind in ("npm_build", "npm_all"):
        if not shutil.which("npm"):
            return False, "npm is not installed on this server.", ""
        if not (app_dir / "package.json").is_file():
            return False, "package.json not found in this project.", ""
        cmds.append(["npm", "run", "build"])
    elif task_kind == "pip_install":
        if not (app_dir / "requirements.txt").is_file():
            return False, "requirements.txt not found in this project.", ""
        cmds.append([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    elif task_kind == "composer_install":
        if not shutil.which("composer"):
            return False, "Composer binary is not installed (Workshop Blade/Laravel bridge works automatically without Composer).", ""
        cmds.append(["composer", "install", "--no-interaction"])

    if not cmds:
        return False, "Unknown build task.", ""

    log_file = _app_logs_root() / f"{slug}.log"
    combined_out: list[str] = []
    for cmd in cmds:
        try:
            proc = subprocess.run(cmd, cwd=str(app_dir), capture_output=True, text=True, timeout=180)
            out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            combined_out.append(f"$ {' '.join(cmd)}\n{out}")
            with open(log_file, "ab") as lf:
                lf.write(f"\n[{now_iso()}] $ {' '.join(cmd)}\n{out}\n".encode("utf-8"))
            if proc.returncode != 0:
                return False, f"Command '{' '.join(cmd)}' exited with code {proc.returncode}.", "\n\n".join(combined_out)[-5000:]
        except Exception as exc:
            return False, f"Build failed: {exc}", "\n\n".join(combined_out)[-5000:]

    return True, f"Completed build task '{task_kind}' for '{slug}'.", "\n\n".join(combined_out)[-5000:]


def _proxy_to_app_port(
    port: int,
    subpath: str,
    method: str,
    query: dict[str, Any],
    form: dict[str, Any],
    json_body: dict[str, Any] | None,
    req_headers: dict[str, str] | None = None,
) -> tuple[int, str, bytes | str, dict[str, str]] | None:
    if not (3201 <= port <= 3999):
        return None
    qs_parts = []
    for k, v in (query or {}).items():
        if k in ("ws_app_host", "ws_sub"):
            continue
        if not isinstance(v, list):
            qs_parts.append(f"{quote(str(k))}={quote(str(v))}")
    qs = "&".join(qs_parts)
    clean_sub = "/" + subpath.lstrip("/")
    target_url = f"http://127.0.0.1:{port}{clean_sub}" + (f"?{qs}" if qs else "")

    body_bytes: bytes | None = None
    headers_out: dict[str, str] = {"X-Forwarded-Proto": "http"}
    if req_headers:
        for hk in ("accept", "authorization", "x-workshop-key", "x-forwarded-host", "host"):
            if req_headers.get(hk):
                headers_out[hk] = str(req_headers[hk])

    if method.upper() in ("POST", "PUT", "PATCH"):
        if json_body is not None:
            body_bytes = json.dumps(json_body).encode("utf-8")
            headers_out["Content-Type"] = "application/json; charset=utf-8"
        elif form:
            body_bytes = "&".join(f"{quote(str(k))}={quote(str(v))}" for k, v in form.items() if not isinstance(v, list)).encode("utf-8")
            headers_out["Content-Type"] = "application/x-www-form-urlencoded"

    req = urllib.request.Request(target_url, data=body_bytes, headers=headers_out, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            ctype = resp.headers.get("Content-Type", "text/html; charset=utf-8")
            return resp.status, ctype, resp.read(), {"Cache-Control": "no-cache"}
    except urllib.error.HTTPError as he:
        return he.code, he.headers.get("Content-Type", "text/html; charset=utf-8"), he.read(), {}
    except Exception as exc:
        return 502, "text/plain; charset=utf-8", f"Studio App Proxy 502 Bad Gateway: {exc}", {}


# ---------------------------------------------------------------------------
# ZIP Import & Multi-Framework Scaffolding (Laravel, React, Node.js, Python, Android)
# ---------------------------------------------------------------------------

def install_app_zip(
    zip_bytes: bytes,
    app_name: str = "",
    domains_raw: str = "",
    folder_path: str = "",
    doc_root: str = "",
    auto_db: bool = True,
    db_engine: str = "sqlite",
    db_filename: str = "app.db",
    initial_table: str = "app_items",
    auto_start: bool = False,
) -> tuple[bool, str]:
    """Safely extract an uploaded Laravel, React, Node.js, Python, or SPA project .zip into ws-content/apps/<folder>/."""
    if not zip_bytes or len(zip_bytes) > 64 * 1024 * 1024:
        return False, "Invalid or oversized ZIP package (max 64MB)."
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except Exception as exc:
        return False, f"Invalid ZIP archive: {exc}"

    names = [n for n in zf.namelist() if not n.startswith("__MACOSX")]
    if not names:
        return False, "ZIP archive is empty."

    top_dirs = {n.split("/", 1)[0] for n in names if "/" in n}
    strip_prefix = ""
    if len(top_dirs) == 1 and all(n.startswith(next(iter(top_dirs)) + "/") or n == next(iter(top_dirs)) for n in names):
        strip_prefix = next(iter(top_dirs)) + "/"

    raw_slug = app_name.strip() or (strip_prefix.rstrip("/") if strip_prefix else "custom-app")
    clean_folder = _safe_folder_rel(folder_path)
    slug = _safe_app_slug(raw_slug or (Path(clean_folder).name if clean_folder else "custom-app"))
    if not clean_folder:
        clean_folder = slug

    app_dir = (apps_root() / clean_folder).resolve()
    if not _is_within_dir(app_dir, apps_root()):
        return False, "Invalid app folder path."
    app_dir.mkdir(parents=True, exist_ok=True)

    for info in zf.infolist():
        if info.is_dir() or info.filename.startswith("__MACOSX"):
            continue
        rel_name = info.filename[len(strip_prefix):] if strip_prefix and info.filename.startswith(strip_prefix) else info.filename
        rel_name = rel_name.lstrip("/\\")
        if not rel_name or ".." in Path(rel_name).parts:
            continue
        dest = (app_dir / rel_name).resolve()
        if not _is_within_dir(dest, app_dir):
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(zf.read(info.filename))

    fw = detect_framework(app_dir)
    clean_doc = _safe_doc_root_rel(doc_root)
    domains = []
    for chunk in re.split(r"[\s,;]+", domains_raw or ""):
        norm = _normalize_domain(chunk)
        if norm and norm not in domains:
            domains.append(norm)

    meta = _get_apps_meta()
    entry: dict[str, Any] = {
        "name": app_name.strip() or slug.replace("-", " ").title(),
        "folder": clean_folder,
        "doc_root": clean_doc,
        "framework": fw,
        "status": "active",
        "created_at": now_iso(),
        "published_at": now_iso(),
        "start_cmd": _suggested_start_cmd(app_dir, fw),
    }
    recs = [
        {
            "host": d,
            "kind": "subdomain" if d.endswith((".workshop.local", ".localhost", ".local")) else "domain",
            "registrar": "custom",
            "doc_root": clean_doc,
            "verify_token": generate_verify_token(d),
            "enabled": True,
        }
        for d in domains
    ]
    _set_app_domain_records(entry, recs)
    meta[slug] = entry
    _save_apps_meta(meta)

    notes: list[str] = []
    if auto_db and db_engine != "none":
        try:
            from ws_includes.project_db import ensure_project_has_database
            ok_db, msg_db, _ = ensure_project_has_database(
                f"studio:{slug}",
                db_filename=db_filename or "app.db",
                initial_table=initial_table or "app_items",
            )
            if ok_db:
                notes.append(msg_db)
        except Exception:
            pass

    if auto_start and entry.get("start_cmd"):
        ok_s, msg_s = start_app_service(slug, ensure_db=False)
        if ok_s:
            notes.append(msg_s)

    tail = (" (" + " · ".join(notes) + ")") if notes else ""
    return True, f"Mounted {fw.upper()} project '{slug}' in folder 'ws-content/apps/{clean_folder}' at /apps/{slug}/.{tail}"


def _write_laravel_starter(app_dir: Path, slug: str, name: str) -> None:
    (app_dir / "routes").mkdir(exist_ok=True)
    (app_dir / "resources" / "views" / "layouts").mkdir(parents=True, exist_ok=True)
    (app_dir / "public").mkdir(exist_ok=True)
    (app_dir / "artisan").write_text("#!/usr/bin/env php\n<?php // Workshop Laravel Bridge\n", encoding="utf-8")
    (app_dir / "composer.json").write_text(
        json.dumps({"name": f"workshop/{slug}", "require": {"laravel/framework": "^11.0"}}, indent=2),
        encoding="utf-8",
    )
    (app_dir / ".env").write_text(
        f'APP_NAME="{name}"\nAPP_ENV=production\nAPP_URL=/apps/{slug}\nWORKSHOP_API_BASE=/ws-json/app/v1\n',
        encoding="utf-8",
    )
    (app_dir / "routes" / "web.php").write_text(
        "<?php\n\nuse Illuminate\\Support\\Facades\\Route;\n\n"
        "Route::get('/', function () {\n"
        "    return view('welcome');\n"
        "});\n\n"
        "Route::get('/dashboard', function () {\n"
        "    return view('dashboard');\n"
        "});\n",
        encoding="utf-8",
    )
    (app_dir / "routes" / "api.php").write_text(
        "<?php\n\nuse Illuminate\\Support\\Facades\\Route;\n\n"
        "Route::get('/status', function () {\n"
        "    return response()->json(['app' => '" + name.replace("'", "") + "', 'engine' => 'Workshop Laravel Bridge', 'status' => 'running']);\n"
        "});\n",
        encoding="utf-8",
    )
    (app_dir / "resources" / "views" / "layouts" / "app.blade.php").write_text(
        """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{{ $appName }} — Laravel on Workshop</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }
    header { background: #0f172a; color: #fff; padding: 14px 28px; display: flex; justify-content: space-between; align-items: center; }
    header a { color: #38bdf8; text-decoration: none; margin-left: 16px; font-weight: 600; }
    .container { max-width: 980px; margin: 32px auto; padding: 0 20px; }
    .card { background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 24px; margin-bottom: 20px; }
    .tag { display: inline-block; background: #fee2e2; color: #b91c1c; padding: 3px 10px; border-radius: 5px; font-size: 12px; font-weight: 700; }
  </style>
</head>
<body>
  <header>
    <div><strong>{{ $appName }}</strong> <span class="tag">Laravel Blade Bridge</span></div>
    <nav>
      <a href="{{ $baseUrl }}/">Home</a>
      <a href="{{ $baseUrl }}/dashboard">Dashboard</a>
      <a href="{{ $baseUrl }}/api/status">API Status</a>
      <a href="/ws-admin/app-studio">Studio</a>
    </nav>
  </header>
  <main class="container">
    @yield('content')
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )
    (app_dir / "resources" / "views" / "welcome.blade.php").write_text(
        """@extends('layouts.app')
@section('content')
<div class="card">
  <h1 style="margin-top:0;">Welcome to {{ $appName }}</h1>
  <p>Running inside <strong>Workshop Python Universal Framework Runtime</strong> with full Blade template &amp; Laravel route bridging.</p>
  <p>Workshop CMS Posts Loaded: <strong>{{ $postsCount }}</strong> · Data Collections: <strong>{{ $collectionsCount }}</strong></p>
</div>
<div class="card">
  <h3>Latest Backend Records</h3>
  <ul>
  @foreach($posts as $post)
    <li><strong>{{ $post['post_title'] }}</strong> — <span>{{ $post['post_date'] }}</span></li>
  @endforeach
  </ul>
</div>
@endsection
""",
        encoding="utf-8",
    )
    (app_dir / "resources" / "views" / "dashboard.blade.php").write_text(
        """@extends('layouts.app')
@section('content')
<div class="card">
  <h1 style="margin-top:0;">{{ $appName }} — Control Panel</h1>
  <p>Mount Point: <code>{{ $appUrl }}</code> · Workshop BaaS API: <code>/ws-json/app/v1/</code></p>
</div>
@endsection
""",
        encoding="utf-8",
    )


def _write_react_starter(app_dir: Path, slug: str, name: str) -> None:
    (app_dir / "src").mkdir(parents=True, exist_ok=True)
    (app_dir / "dist").mkdir(parents=True, exist_ok=True)
    (app_dir / ".env").write_text(
        f'VITE_APP_NAME="{name}"\nVITE_WORKSHOP_API=/ws-json/app/v1\nAPP_URL=/apps/{slug}\n',
        encoding="utf-8",
    )
    (app_dir / "package.json").write_text(
        json.dumps(
            {
                "name": slug,
                "private": True,
                "version": "1.0.0",
                "type": "module",
                "scripts": {
                    "dev": "vite --host 127.0.0.1",
                    "build": "vite build",
                    "preview": "vite preview --host 127.0.0.1",
                },
                "dependencies": {"react": "^18.3.1", "react-dom": "^18.3.1"},
                "devDependencies": {"@vitejs/plugin-react": "^4.3.2", "vite": "^5.4.0"},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (app_dir / "vite.config.js").write_text(
        "import { defineConfig } from 'vite';\nimport react from '@vitejs/plugin-react';\n\nexport default defineConfig({\n  plugins: [react()],\n  base: './',\n});\n",
        encoding="utf-8",
    )
    (app_dir / "index.html").write_text(
        f'<!DOCTYPE html>\n<html lang="en">\n<head><meta charset="UTF-8" /><meta name="viewport" content="width=device-width, initial-scale=1.0" /><title>{esc_html(name)} — React</title></head>\n<body><div id="root"></div><script type="module" src="/src/main.jsx"></script></body>\n</html>\n',
        encoding="utf-8",
    )
    (app_dir / "src" / "main.jsx").write_text(
        "import React from 'react';\nimport { createRoot } from 'react-dom/client';\nimport App from './App.jsx';\ncreateRoot(document.getElementById('root')).render(<App />);\n",
        encoding="utf-8",
    )
    (app_dir / "src" / "App.jsx").write_text(
        f"""import React, {{ useEffect, useState }} from 'react';

export default function App() {{
  const [gateway, setGateway] = useState(null);
  const [items, setItems] = useState([]);

  useEffect(() => {{
    fetch('/ws-json/app/v1/').then(r => r.json()).then(setGateway).catch(() => null);
    fetch('/ws-json/ws/v2/posts?per_page=6').then(r => r.json()).then(d => setItems(d.items || [])).catch(() => null);
  }}, []);

  return (
    <div style={{{{ fontFamily: 'system-ui, sans-serif', maxWidth: 920, margin: '40px auto', padding: '0 20px' }}}}>
      <h1>{name}</h1>
      <p>React + Vite Application powered by Workshop Studio BaaS.</p>
      <pre style={{{{ background: '#0f172a', color: '#e2e8f0', padding: 16, borderRadius: 8 }}}}>
        {{JSON.stringify(gateway, null, 2)}}
      </pre>
      <h3>Recent CMS Posts ({{items.length}})</h3>
      <ul>
        {{items.map(it => <li key={{it.id}}>{{it.title?.rendered || it.id}}</li>)}}
      </ul>
    </div>
  );
}}
""",
        encoding="utf-8",
    )
    # Prebuilt ready-to-serve index.html inside dist/ so the React app renders cleanly on second 0 even before npm install/build
    (app_dir / "dist" / "index.html").write_text(
        f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_html(name)} — React SPA on Workshop Studio</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
    header {{ background: #0f172a; color: #f8fafc; padding: 16px 28px; border-bottom: 3px solid #0284c7; display: flex; justify-content: space-between; align-items: center; }}
    main {{ max-width: 940px; margin: 32px auto; padding: 0 20px; display: grid; gap: 18px; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 22px; }}
    pre {{ background: #0f172a; color: #e2e8f0; padding: 14px; border-radius: 8px; overflow: auto; font-size: 13px; }}
    .row {{ padding: 10px 0; border-bottom: 1px solid #f1f5f9; }}
    .row:last-child {{ border-bottom: none; }}
  </style>
</head>
<body>
  <header>
    <div><strong>{esc_html(name)}</strong> <span style="opacity:0.75;font-size:13px;margin-left:10px;">React + Vite Ready</span></div>
    <a href="/ws-admin/app-studio" style="color:#38bdf8;text-decoration:none;font-weight:600;font-size:13px;">Workshop Studio</a>
  </header>
  <main>
    <div class="card">
      <h2 style="margin:0 0 8px;">{esc_html(name)}</h2>
      <p style="margin:0;color:#475569;">React source resides in <code>src/App.jsx</code>. Click <strong>Build (npm)</strong> in Studio anytime to compile custom JSX updates into <code>dist/</code>.</p>
    </div>
    <div class="card">
      <h3 style="margin:0 0 10px;">Live Backend Gateway (<code>/ws-json/app/v1/</code>)</h3>
      <pre id="gw">Connecting to Workshop BaaS...</pre>
    </div>
    <div class="card">
      <h3 style="margin:0 0 10px;">Live Published Content</h3>
      <div id="posts">Loading...</div>
    </div>
  </main>
  <script>
    fetch('/ws-json/app/v1/').then(r => r.json()).then(d => {{
      document.getElementById('gw').textContent = JSON.stringify(d, null, 2);
    }}).catch(err => {{ document.getElementById('gw').textContent = 'Error: ' + err; }});
    fetch('/ws-json/ws/v2/posts?per_page=6').then(r => r.json()).then(d => {{
      const box = document.getElementById('posts');
      box.replaceChildren();
      (d.items || []).forEach(it => {{
        const div = document.createElement('div');
        div.className = 'row';
        div.textContent = '#' + it.id + ' — ' + ((it.title && it.title.rendered) || it.slug || 'Post');
        box.appendChild(div);
      }});
      if (!(d.items || []).length) box.textContent = 'No posts found.';
    }}).catch(() => {{}});
  </script>
</body>
</html>
""",
        encoding="utf-8",
    )


def _write_nodejs_starter(app_dir: Path, slug: str, name: str) -> None:
    cms_port = getattr(ws_config, "PORT", None) or os.environ.get("PORT", "3000")
    (app_dir / ".env").write_text(
        f'APP_NAME="{name}"\nNODE_ENV=production\nWORKSHOP_API_BASE=http://127.0.0.1:{cms_port}/ws-json/app/v1\n',
        encoding="utf-8",
    )
    (app_dir / "package.json").write_text(
        json.dumps(
            {
                "name": slug,
                "version": "1.0.0",
                "main": "server.js",
                "scripts": {"start": "node server.js"},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    safe_title_js = json.dumps(name)
    safe_slug_js = json.dumps(slug)
    (app_dir / "server.js").write_text(
        f"""const http = require('http');

const PORT = Number(process.env.PORT || 3201);
const HOST = process.env.HOST || '127.0.0.1';
const APP_NAME = {safe_title_js};
const APP_SLUG = {safe_slug_js};

const items = [
  {{ id: 1, title: 'Node.js Worker Pool Ready', status: 'active' }},
  {{ id: 2, title: 'Workshop BaaS Connected', status: 'active' }},
];

function esc(s) {{
  return String(s).replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
}}

const server = http.createServer((req, res) => {{
  const urlPath = (req.url || '/').split('?')[0];
  const dbEngine = process.env.DB_CONNECTION || (process.env.APP_DB_PATH ? 'sqlite' : 'none');
  const dbReady = Boolean(process.env.APP_DB_PATH || process.env.DATABASE_URL);
  if (urlPath === '/api/health') {{
    res.writeHead(200, {{ 'Content-Type': 'application/json; charset=utf-8' }});
    res.end(JSON.stringify({{ ok: true, app: APP_NAME, slug: APP_SLUG, runtime: 'Node.js ' + process.version, port: PORT, database: {{ engine: dbEngine, configured: dbReady }} }}));
    return;
  }}
  if (urlPath === '/api/items' && req.method === 'GET') {{
    res.writeHead(200, {{ 'Content-Type': 'application/json; charset=utf-8' }});
    res.end(JSON.stringify({{ items }}));
    return;
  }}
  if (urlPath === '/api/items' && req.method === 'POST') {{
    let raw = '';
    req.on('data', chunk => {{ if (raw.length < 65536) raw += chunk; }});
    req.on('end', () => {{
      try {{
        const data = JSON.parse(raw || '{{}}');
        const created = {{ id: items.length + 1, title: String(data.title || 'New Task').slice(0, 120), status: 'active' }};
        items.unshift(created);
        res.writeHead(201, {{ 'Content-Type': 'application/json; charset=utf-8' }});
        res.end(JSON.stringify(created));
      }} catch (err) {{
        res.writeHead(400, {{ 'Content-Type': 'application/json' }});
        res.end(JSON.stringify({{ error: 'Invalid JSON' }}));
      }}
    }});
    return;
  }}

  const rows = items.map(it => `<li style="padding:8px 0;border-bottom:1px solid #e2e8f0;"><strong>#${{it.id}}</strong> — ${{esc(it.title)}}</li>`).join('');
  res.writeHead(200, {{ 'Content-Type': 'text/html; charset=utf-8' }});
  res.end(`<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>${{esc(APP_NAME)}} — Node.js Runtime</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
    header {{ background: #0f172a; color: #fff; padding: 16px 28px; display: flex; justify-content: space-between; align-items: center; border-bottom: 3px solid #16a34a; }}
    main {{ max-width: 860px; margin: 32px auto; padding: 0 20px; display: grid; gap: 16px; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 22px; }}
  </style>
</head>
<body>
  <header>
    <div><strong>${{esc(APP_NAME)}}</strong> <span style="font-size:13px;opacity:0.75;margin-left:8px;">Node.js ${{process.version}} Live Server (Port ${{PORT}})</span></div>
    <a href="/ws-admin/app-studio" style="color:#4ade80;text-decoration:none;font-weight:600;font-size:13px;">Studio Admin</a>
  </header>
  <main>
    <div class="card">
      <h2 style="margin:0 0 8px;">Running Directly from Studio Managed Node.js Supervisor</h2>
      <p style="margin:0;color:#475569;">Process path: <code>server.js</code> · Live JSON health endpoint: <code>./api/health</code> · Database: <strong>${{esc(dbReady ? dbEngine.toUpperCase() + ' Connected' : 'Not configured')}}</strong> (<a href="/ws-admin/database?tab=projects">Manage DB</a>)</p>
    </div>
    <div class="card">
      <h3 style="margin:0 0 10px;">Live Node.js Items Endpoint</h3>
      <ul style="list-style:none;padding:0;margin:0;">${{rows}}</ul>
    </div>
  </main>
</body>
</html>`);
}});

server.listen(PORT, HOST, () => {{
  console.log('Workshop Node.js app listening on http://' + HOST + ':' + PORT);
}});
""",
        encoding="utf-8",
    )


def _write_android_pwa_starter(app_dir: Path, slug: str, name: str, domain_host: str = "android.workshop.local") -> None:
    (app_dir / ".android_studio_app").write_text("android-pwa-v1\n", encoding="utf-8")
    (app_dir / "android").mkdir(exist_ok=True)
    (app_dir / ".env").write_text(
        f'APP_NAME="{name}"\nAPP_BUNDLE_ID=org.workshop.{slug.replace("-", "")}\nSUBDOMAIN={domain_host}\nWORKSHOP_API_BASE=/ws-json/app/v1\n',
        encoding="utf-8",
    )
    mount_prefix = f"/apps/{slug}"
    manifest = {
        "name": name,
        "short_name": name[:16],
        "start_url": f"{mount_prefix}/",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#0f172a",
        "theme_color": "#0f766e",
        "icons": [
            {"src": "/public/assets/aistudio/workshop_ms_8a71a585.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    (app_dir / "manifest.webmanifest").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (app_dir / "sw.js").write_text(
        "const CACHE='ws-android-v1';\n"
        "self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(['./']))));\n"
        "self.addEventListener('fetch',e=>e.respondWith(fetch(e.request).catch(()=>caches.match(e.request))));\n",
        encoding="utf-8",
    )
    (app_dir / "android" / "MainActivity.kt").write_text(
        f"""package org.workshop.{slug.replace("-", "")}

import android.os.Bundle
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {{
    override fun onCreate(savedInstanceState: Bundle?) {{
        super.onCreate(savedInstanceState)
        val webView = WebView(this)
        webView.settings.javaScriptEnabled = true
        webView.settings.domStorageEnabled = true
        webView.webViewClient = WebViewClient()
        webView.loadUrl("http://{domain_host}/")
        setContentView(webView)
    }}
}}
""",
        encoding="utf-8",
    )
    (app_dir / "index.html").write_text(
        f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0" />
  <meta name="theme-color" content="#0f766e" />
  <link rel="manifest" href="/apps/{esc_attr(slug)}/manifest.webmanifest" />
  <title>{esc_html(name)} — Android App</title>
  <style>
    :root {{ --bg:#f1f5f9; --shell:#ffffff; --ink:#0f172a; --muted:#475569; --accent:#0f766e; --line:#e2e8f0; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:system-ui,-apple-system,'Roboto',sans-serif; background:#0f172a; color:var(--ink); min-height:100vh; display:flex; align-items:center; justify-content:center; padding:18px; }}
    .stage {{ width:100%; max-width:980px; display:grid; grid-template-columns:390px 1fr; gap:24px; align-items:start; }}
    @media (max-width:860px) {{ body {{ padding:0; background:var(--bg); display:block; }} .stage {{ grid-template-columns:1fr; gap:0; }} .info-col {{ display:none; }} }}
    .phone {{ background:var(--shell); border-radius:28px; border:8px solid #1e293b; overflow:hidden; box-shadow:0 24px 60px rgba(0,0,0,0.45); }}
    @media (max-width:860px) {{ .phone {{ border-radius:0; border:none; min-height:100vh; box-shadow:none; }} }}
    .statusbar {{ background:#0f766e; color:#ecfdf5; font-size:11px; font-weight:600; padding:8px 16px; display:flex; justify-content:space-between; }}
    .appbar {{ background:#0f766e; color:#fff; padding:12px 16px 16px; display:flex; justify-content:space-between; align-items:center; }}
    .appbar h1 {{ margin:0; font-size:18px; font-weight:700; }}
    .screen {{ padding:14px; background:#f8fafc; min-height:500px; display:grid; gap:12px; align-content:start; }}
    .card {{ background:#fff; border:1px solid var(--line); border-radius:14px; padding:14px; }}
    .task-row {{ display:flex; justify-content:space-between; align-items:center; gap:10px; padding:10px 0; border-bottom:1px solid #f1f5f9; }}
    .task-row:last-child {{ border-bottom:none; padding-bottom:0; }}
    .btn {{ background:var(--accent); color:#fff; border:none; border-radius:10px; padding:10px 14px; font-weight:600; cursor:pointer; font-size:13px; text-decoration:none; display:inline-block; }}
    .btn-ghost {{ background:#f1f5f9; color:#0f172a; border:1px solid #cbd5e1; }}
    input, select {{ width:100%; padding:10px 12px; border:1px solid #cbd5e1; border-radius:10px; font:inherit; font-size:13px; }}
    .info-col {{ background:#1e293b; color:#e2e8f0; border:1px solid #334155; border-radius:18px; padding:24px; display:grid; gap:16px; }}
    .info-col h2 {{ margin:0; color:#fff; font-size:20px; }}
    .kv {{ display:grid; grid-template-columns:130px 1fr; gap:6px 12px; font-size:13px; padding:12px; background:#0f172a; border-radius:12px; border:1px solid #334155; }}
    code {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px; color:#5eead4; }}
  </style>
</head>
<body>
  <div class="stage">
    <div class="phone">
      <div class="statusbar">
        <span>ANDROID 14 · MATERIAL 3</span>
        <span id="hostBadge">{esc_html(domain_host)}</span>
      </div>
      <div class="appbar">
        <div>
          <h1>{esc_html(name)}</h1>
          <div style="font-size:11.5px;opacity:0.88;">Connected via Subdomain &amp; BaaS</div>
        </div>
        <button class="btn" style="background:rgba(255,255,255,0.18);padding:6px 10px;font-size:12px;" onclick="loadTasks()">Refresh</button>
      </div>
      <div class="screen">
        <div class="card">
          <div style="font-size:12px;font-weight:700;color:#0f766e;margin-bottom:8px;">QUICK TASK ENTRY</div>
          <form onsubmit="addTask(event)" style="display:grid;gap:8px;">
            <input id="taskTitle" type="text" placeholder="Enter mobile task or field update..." required />
            <div style="display:flex;gap:8px;">
              <select id="taskPriority">
                <option value="High">Priority: High</option>
                <option value="Normal" selected>Priority: Normal</option>
                <option value="Low">Priority: Low</option>
              </select>
              <button type="submit" class="btn" style="white-space:nowrap;">+ Add</button>
            </div>
          </form>
          <div id="saveNote" style="font-size:12px;color:#475569;margin-top:6px;"></div>
        </div>

        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <strong style="font-size:13px;">Synced Android Feed</strong>
            <span id="syncMode" style="font-size:11.5px;color:#0f766e;font-weight:600;">Connecting...</span>
          </div>
          <div id="taskList">Loading mobile tasks...</div>
        </div>

        <div class="card" style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
          <div style="font-size:12px;color:#475569;">Installable WebAPK &amp; Kotlin Studio Project</div>
          <a href="/ws-admin/app-studio" class="btn btn-ghost" style="padding:7px 10px;font-size:12px;">Studio Admin</a>
        </div>
      </div>
    </div>

    <aside class="info-col">
      <div>
        <div style="font-size:11px;font-weight:700;letter-spacing:0.06em;color:#5eead4;">LIVE STUDIO DEMO APP</div>
        <h2 style="margin-top:4px;">{esc_html(name)}</h2>
        <p style="margin:8px 0 0;color:#94a3b8;font-size:13.5px;line-height:1.55;">
          This Android WebApp + PWA demo proves Workshop Studio&apos;s subdomain routing, BaaS database sync, offline service worker, and native OS export all operate end to end.
        </p>
      </div>
      <div class="kv">
        <span style="color:#94a3b8;">Active Host</span><code id="curHost">loading...</code>
        <span style="color:#94a3b8;">Subdomain</span><code>{esc_html(domain_host)}</code>
        <span style="color:#94a3b8;">Mount Path</span><code>/apps/{esc_html(slug)}/</code>
        <span style="color:#94a3b8;">BaaS API</span><code>/ws-json/app/v1/collections/mobile_tasks</code>
        <span style="color:#94a3b8;">Native Wrapper</span><code>android/MainActivity.kt</code>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;">
        <a class="btn" href="/apps/{esc_attr(slug)}/">Open Mount Path</a>
        <a class="btn btn-ghost" href="/ws-admin/app-builder">Export Android / Multi-OS</a>
      </div>
    </aside>
  </div>

  <script>
    if ('serviceWorker' in navigator) {{
      navigator.serviceWorker.register('/apps/{esc_attr(slug)}/sw.js').catch(() => {{}});
    }}
    document.getElementById('curHost').textContent = window.location.host + window.location.search;
    const STORAGE_KEY = 'ws_demo_android_local_tasks';

    async function loadTasks() {{
      const list = document.getElementById('taskList');
      const mode = document.getElementById('syncMode');
      try {{
        const res = await fetch('/ws-json/app/v1/collections/mobile_tasks');
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const data = await res.json();
        const items = data.items || [];
        mode.textContent = 'Live BaaS (' + items.length + ')';
        renderItems(items);
      }} catch (e) {{
        const cached = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
        mode.textContent = 'Offline Cache';
        renderItems(cached);
      }}
    }}

    function renderItems(items) {{
      const list = document.getElementById('taskList');
      list.replaceChildren();
      if (!items.length) {{
        list.textContent = 'No mobile tasks yet.';
        return;
      }}
      items.forEach(it => {{
        const d = it.data || it;
        const row = document.createElement('div');
        row.className = 'task-row';
        const left = document.createElement('div');
        const title = document.createElement('div');
        title.style.fontWeight = '600';
        title.style.fontSize = '13.5px';
        title.textContent = d.title || 'Task #' + it.id;
        const meta = document.createElement('div');
        meta.style.fontSize = '11.5px';
        meta.style.color = '#64748b';
        meta.textContent = (d.priority || 'Normal') + ' · ' + (d.status || 'Open');
        left.appendChild(title);
        left.appendChild(meta);
        const badge = document.createElement('span');
        badge.style.fontSize = '11px';
        badge.style.fontWeight = '700';
        badge.style.color = '#0f766e';
        badge.textContent = '#' + it.id;
        row.appendChild(left);
        row.appendChild(badge);
        list.appendChild(row);
      }});
    }}

    async function addTask(ev) {{
      ev.preventDefault();
      const titleEl = document.getElementById('taskTitle');
      const prioEl = document.getElementById('taskPriority');
      const noteEl = document.getElementById('saveNote');
      const title = titleEl.value.trim();
      if (!title) return;
      const payload = {{ title, priority: prioEl.value, status: 'Active', device: 'Android Mobile' }};
      try {{
        const res = await fetch('/ws-json/app/v1/collections/mobile_tasks', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload),
        }});
        if (res.ok) {{
          titleEl.value = '';
          noteEl.textContent = 'Saved live to Workshop BaaS SQLite database.';
          loadTasks();
          return;
        }}
      }} catch (_) {{}}
      // Graceful browser-local fallback if viewing anonymously without login/API key
      const local = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
      local.unshift({{ id: 'L' + (local.length + 1), data: payload }});
      localStorage.setItem(STORAGE_KEY, JSON.stringify(local));
      titleEl.value = '';
      noteEl.textContent = 'Saved to device storage (sign in or set API key for server persistence).';
      renderItems(local);
    }}

    loadTasks();
  </script>
</body>
</html>
""",
        encoding="utf-8",
    )


def ensure_demo_android_app(force: bool = False) -> bool:
    """Idempotently seed a working Demo Android App bound to a subdomain (`android.workshop.local`)."""
    global _DEMO_SEED_CHECKED
    if _DEMO_SEED_CHECKED and not force:
        return False
    _DEMO_SEED_CHECKED = True
    try:
        already_seeded = get_option("ws_studio_demo_android_seeded", False)
        demo_dir = (apps_root() / "demo-android").resolve()
        if already_seeded and not force:
            return False
        if not demo_dir.is_dir() or force:
            _ensure_tables()
            create_collection(
                "mobile_tasks",
                "Mobile App Tasks",
                [{"name": "title", "type": "text"}, {"name": "priority", "type": "text"}, {"name": "status", "type": "text"}],
                public_read=True,
            )
            if not list_collection_records("mobile_tasks", limit=1):
                insert_collection_record("mobile_tasks", {"title": "Verify Subdomain Routing on Android", "priority": "High", "status": "Active"}, owner_id=1)
                insert_collection_record("mobile_tasks", {"title": "Sync Live BaaS Collection Feed", "priority": "Normal", "status": "Active"}, owner_id=1)
                insert_collection_record("mobile_tasks", {"title": "Build Release Android APK Suite", "priority": "Normal", "status": "Ready"}, owner_id=1)

            demo_dir.mkdir(parents=True, exist_ok=True)
            _write_android_pwa_starter(demo_dir, "demo-android", "Pulse Android Hub (Demo)", "android.workshop.local")

            meta = _get_apps_meta()
            meta["demo-android"] = {
                "name": "Pulse Android Hub (Demo)",
                "description": "Live working Demo Android Mobile App bound to subdomain android.workshop.local with BaaS API sync.",
                "version": "1.0.0",
                "framework": "android-pwa",
                "status": "active",
                "domains": ["android.workshop.local", "demo.localhost", "android.localhost"],
                "created_at": now_iso(),
                "published_at": now_iso(),
            }
            _save_apps_meta(meta)
        update_option("ws_studio_demo_android_seeded", True)
        return True
    except Exception:
        return False


def restore_demo_android_app() -> tuple[bool, str]:
    ok = ensure_demo_android_app(force=True)
    if ok:
        return True, "Restored live Demo Android App ('demo-android') on subdomain 'android.workshop.local'."
    return False, "Could not restore Demo Android App."


def scaffold_starter_app(
    slug: str,
    name: str,
    framework: str,
    domains_raw: str = "",
    auto_start: bool = False,
    folder_path: str = "",
    doc_root: str = "",
    registrar: str = "custom",
    auto_db: bool = True,
    db_engine: str = "sqlite",
    db_filename: str = "app.db",
    initial_table: str = "app_items",
    ext_host: str = "127.0.0.1",
    ext_port: str = "",
    ext_db_name: str = "",
    ext_user: str = "",
    ext_password: str = "",
) -> tuple[bool, str]:
    """Create a ready-to-run Laravel MVC, React, Node.js, Python, Android PWA, or SPA starter project inside its isolated folder."""
    clean_folder = _safe_folder_rel(folder_path)
    raw_slug = slug.strip() or name.strip() or (Path(clean_folder).name if clean_folder else "app")
    slug = _safe_app_slug(raw_slug)
    meta = _get_apps_meta()
    if not clean_folder:
        clean_folder = slug
    # Ensure distinct slug if slug already points to another folder
    if slug in meta and _safe_folder_rel(str(meta[slug].get("folder", slug))) != clean_folder:
        slug = _safe_app_slug(clean_folder.replace("/", "-"))

    name = (name or slug).strip()
    app_dir = (apps_root() / clean_folder).resolve()
    if not _is_within_dir(app_dir, apps_root()):
        return False, "Invalid app folder path."
    app_dir.mkdir(parents=True, exist_ok=True)

    domains: list[str] = []
    for chunk in re.split(r"[\s,;]+", domains_raw or ""):
        norm = _normalize_domain(chunk)
        if norm and norm not in domains:
            domains.append(norm)

    if framework == "laravel":
        _write_laravel_starter(app_dir, slug, name)
    elif framework == "react":
        _write_react_starter(app_dir, slug, name)
    elif framework in ("nodejs", "node"):
        framework = "nodejs"
        _write_nodejs_starter(app_dir, slug, name)
    elif framework == "android-pwa":
        _write_android_pwa_starter(app_dir, slug, name, domains[0] if domains else f"{slug}.workshop.local")
    elif framework == "python":
        (app_dir / ".env").write_text(f'APP_NAME="{name}"\nAPP_ENV=production\n', encoding="utf-8")
        (app_dir / "app.py").write_text(
            f'''"""
Workshop Python Microservice App: {name}
Mounted automatically at /apps/{slug}/
"""

def handle_request(ctx):
    method = ctx["method"]
    subpath = ctx["subpath"]
    env_map = ctx.get("env") or {{}}
    db_ready = bool(env_map.get("APP_DB_PATH") or env_map.get("DATABASE_URL"))
    db_engine = env_map.get("DB_CONNECTION", "none")
    if subpath == "/api/info":
        return 200, "application/json; charset=utf-8", {{
            "app": {json.dumps(name)},
            "runtime": "Workshop Python Microservice",
            "collections": len(ctx["list_collections"]()),
            "database_configured": db_ready,
            "db_connection": db_engine,
        }}
    rows = ctx["db"].query(f"SELECT ID, post_title, post_status FROM {{ctx['table_prefix']}}posts ORDER BY ID DESC LIMIT 5")
    items = "".join(f"<li>#{{r['ID']}} — {{r['post_title']}} ({{r['post_status']}})</li>" for r in rows)
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{esc_html(name)}</title></head>
<body style="font-family:system-ui,sans-serif;max-width:860px;margin:40px auto;padding:0 20px;">
  <h1>{esc_html(name)} (Python App Runtime)</h1>
  <p>Subpath: <code>{{subpath}}</code> · Method: <code>{{method}}</code> · Project DB: <strong>{{db_engine.upper() if db_ready else 'Not configured'}}</strong></p>
  <p><a href="./api/info">JSON Endpoint</a> · <a href="/ws-admin/database?tab=projects">Manage Project DB</a> · <a href="/ws-admin/app-studio">Back to App Studio</a></p>
  <h3>Connected Workshop Database Records</h3>
  <ul>{{items}}</ul>
</body></html>"""
    return 200, "text/html; charset=utf-8", html
''',
            encoding="utf-8",
        )
    else:
        framework = "spa"
        (app_dir / ".env").write_text(f'APP_NAME="{name}"\n', encoding="utf-8")
        (app_dir / "index.html").write_text(
            f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{esc_html(name)} — Workshop SPA</title>
</head>
<body style="font-family:system-ui,sans-serif;max-width:820px;margin:48px auto;padding:0 20px;">
  <h1>{esc_html(name)}</h1>
  <p>Connected to Workshop Headless BaaS API at <code>/ws-json/app/v1/</code>.</p>
  <pre id="out" style="background:#0f172a;color:#e2e8f0;padding:16px;border-radius:8px;overflow:auto;">Loading backend metadata...</pre>
  <script>
    fetch('/ws-json/app/v1/').then(r => r.json()).then(d => {{
      document.getElementById('out').textContent = JSON.stringify(d, null, 2);
    }});
  </script>
</body>
</html>
""",
            encoding="utf-8",
        )

    clean_doc = _safe_doc_root_rel(doc_root)
    clean_reg = normalize_registrar(registrar)
    entry: dict[str, Any] = {
        "name": name,
        "folder": clean_folder,
        "doc_root": clean_doc,
        "framework": framework,
        "status": "active",
        "created_at": now_iso(),
        "published_at": now_iso(),
        "start_cmd": _suggested_start_cmd(app_dir, framework),
    }
    recs = [
        {
            "host": d,
            "kind": "subdomain" if d.endswith((".workshop.local", ".localhost", ".local")) else "domain",
            "registrar": clean_reg,
            "doc_root": clean_doc,
            "verify_token": generate_verify_token(d),
            "enabled": True,
        }
        for d in domains
    ]
    _set_app_domain_records(entry, recs)
    meta[slug] = entry
    _save_apps_meta(meta)

    notes: list[str] = []
    if auto_db and db_engine != "none":
        try:
            from ws_includes.project_db import create_project_database
            ok_db, msg_db, _ = create_project_database(
                f"studio:{slug}",
                db_engine=db_engine or "sqlite",
                db_filename=db_filename or "app.db",
                initial_table=initial_table or "app_items",
                ext_host=ext_host or "127.0.0.1",
                ext_port=ext_port or "",
                ext_db_name=ext_db_name or "",
                ext_user=ext_user or "",
                ext_password=ext_password or "",
            )
            notes.append(msg_db if ok_db else f"DB setup note: {msg_db}")
        except Exception:
            pass

    if auto_start or framework == "nodejs":
        if shutil.which("node") and (app_dir / "server.js").is_file():
            ok_s, msg_s = start_app_service(slug, ensure_db=False)
            if ok_s:
                notes.append(msg_s)

    extra_msg = (" (" + " · ".join(notes) + ")") if notes else ""
    return True, f"Created and published {framework.upper()} app '{name}' in folder 'ws-content/apps/{clean_folder}' at /apps/{slug}/.{extra_msg}"


ENTERPRISE_BLUEPRINTS: dict[str, dict[str, Any]] = {
    "erp": {
        "name": "Enterprise ERP & Inventory",
        "slug": "enterprise-erp",
        "framework": "laravel",
        "collection": {"slug": "erp_inventory", "label": "ERP Inventory & Stock", "fields": ["sku", "item_name", "stock_qty", "unit_price", "warehouse"]},
        "sample": {"sku": "SKU-1001", "item_name": "Enterprise Server Rack", "stock_qty": 24, "unit_price": 1450, "warehouse": "Main Hub"},
    },
    "ecommerce": {
        "name": "Commerce Store & Orders",
        "slug": "commerce-hub",
        "framework": "laravel",
        "collection": {"slug": "store_orders", "label": "Store Orders", "fields": ["order_no", "customer_email", "total_amount", "payment_status"]},
        "sample": {"order_no": "ORD-9001", "customer_email": "buyer@company.com", "total_amount": 299.00, "payment_status": "paid"},
    },
    "crm": {
        "name": "Enterprise CRM & Leads",
        "slug": "enterprise-crm",
        "framework": "python",
        "collection": {"slug": "crm_accounts", "label": "CRM Accounts & Leads", "fields": ["company", "contact_name", "email", "stage", "deal_value"]},
        "sample": {"company": "Global Tech Ltd", "contact_name": "Sarah Karim", "email": "sarah@globaltech.io", "stage": "Negotiation", "deal_value": 18500},
    },
    "booking": {
        "name": "Appointments & Service Desk",
        "slug": "booking-desk",
        "framework": "python",
        "collection": {"slug": "service_bookings", "label": "Service Bookings", "fields": ["client_name", "service", "scheduled_date", "status"]},
        "sample": {"client_name": "Dhaka Logistics", "service": "Annual Audit", "scheduled_date": "2026-12-15", "status": "confirmed"},
    },
}


def scaffold_enterprise_blueprint(blueprint_key: str, custom_name: str = "", custom_slug: str = "") -> tuple[bool, str]:
    """One-click provision both a Mounted Enterprise App and its backing BaaS Data Collection."""
    bp = ENTERPRISE_BLUEPRINTS.get(blueprint_key)
    if not bp:
        return False, "Unknown blueprint selected."
    app_name = (custom_name or bp["name"]).strip()
    app_slug = _safe_app_slug(custom_slug or bp["slug"])
    col = bp["collection"]
    fields_schema = [{"name": f, "type": "text"} for f in col["fields"]]
    create_collection(col["slug"], col["label"], fields_schema, public_read=False)
    if not list_collection_records(col["slug"], limit=1):
        insert_collection_record(col["slug"], bp["sample"], owner_id=1)
    ok, msg = scaffold_starter_app(app_slug, app_name, bp["framework"])
    if not ok:
        return False, msg
    return True, f"Deployed '{app_name}' at /apps/{app_slug}/ with BaaS collection '{col['slug']}'."


# ---------------------------------------------------------------------------
# Subdomain Matching & Unified Studio Request Dispatcher
# ---------------------------------------------------------------------------

def match_studio_domain(
    req_headers: dict[str, str] | None = None,
    query: dict[str, str] | None = None,
    allow_query_override: bool = False,
) -> Optional[dict[str, Any]]:
    """
    Match a Studio app by custom domain / subdomain Host header OR `?ws_app_host=<host>` preview override.
    Supports exact bound domains (including registrar + custom doc_root) AND wildcard `<slug>.workshop.local` / `<slug>.localhost`.
    """
    ensure_demo_android_app()
    q = query or {}
    override_host = (
        _normalize_domain(q.get("ws_app_host") or q.get("ws_sub") or "")
        if allow_query_override
        else ""
    )
    header_host = ""
    if req_headers:
        raw_h = req_headers.get("x-forwarded-host") or req_headers.get("host") or ""
        if "," in raw_h:
            raw_h = raw_h.split(",", 1)[0]
        header_host = _normalize_domain(raw_h)

    candidates = [c for c in (override_host, header_host) if c]
    if not candidates:
        return None

    meta = _get_apps_meta()
    routing = get_studio_routing()
    base_dom = routing["preview_base_domain"]

    for cand in candidates:
        # 1. Exact bound custom domain / subdomain match
        for slug, info in meta.items():
            if not isinstance(info, dict) or info.get("status") == "paused":
                continue
            default_dr = _safe_doc_root_rel(str(info.get("doc_root", "") or ""))
            for rec in _get_app_domain_records(info, default_doc_root=default_dr):
                if rec.get("enabled", True) and rec["host"] == cand:
                    app_dir = _resolve_app_dir(slug, info)
                    if _is_within_dir(app_dir, apps_root()) and app_dir.is_dir():
                        return {
                            "slug": slug,
                            "matched_host": cand,
                            "doc_root": rec.get("doc_root") or default_dr,
                            "exact": True,
                            "meta": info,
                        }

        # 2. Automatic wildcard `<slug>.workshop.local` or `<slug>.localhost` match
        for suffix in (f".{base_dom}", ".workshop.local", ".localhost"):
            if cand.endswith(suffix) and len(cand) > len(suffix):
                sub_part = _safe_app_slug(cand[:-len(suffix)])
                info = meta.get(sub_part, {})
                app_dir = _resolve_app_dir(sub_part, info)
                if _is_within_dir(app_dir, apps_root()) and app_dir.is_dir():
                    if info.get("status") != "paused":
                        return {
                            "slug": sub_part,
                            "matched_host": cand,
                            "doc_root": _safe_doc_root_rel(str(info.get("doc_root", "") or "")),
                            "exact": False,
                            "meta": info,
                        }

    return None


def _compile_blade_text(tpl: str, views_dir: Path, ctx: dict[str, Any], depth: int = 0) -> str:
    if depth > 6:
        return tpl

    def _resolve_dot(expr: str) -> Any:
        expr = expr.strip().lstrip("$")
        m = re.match(r"^([a-zA-Z_][a-zA-Z0-9_]*)\s*\[\s*['\"]([^'\"]+)['\"]\s*\]$", expr)
        if m:
            obj = ctx.get(m.group(1))
            return obj.get(m.group(2), "") if isinstance(obj, dict) else ""
        parts = expr.split(".")
        cur: Any = ctx
        for part in parts:
            if isinstance(cur, dict):
                cur = cur.get(part, "")
            elif hasattr(cur, part):
                cur = getattr(cur, part)
            else:
                return ""
        return cur

    ext_m = re.search(r"@extends\(\s*['\"]([^'\"]+)['\"]\s*\)", tpl)
    if ext_m:
        layout_rel = ext_m.group(1).replace(".", "/") + ".blade.php"
        layout_path = (views_dir / layout_rel).resolve()
        tpl_body = re.sub(r"@extends\([^)]+\)", "", tpl, count=1)
        sections: dict[str, str] = {}
        for sec_m in re.finditer(r"@section\(\s*['\"]([^'\"]+)['\"]\s*\)(.*?)@endsection", tpl_body, flags=re.DOTALL):
            sections[sec_m.group(1)] = sec_m.group(2).strip()
        if _is_within_dir(layout_path, views_dir) and layout_path.is_file():
            layout_raw = layout_path.read_text(encoding="utf-8", errors="ignore")
            merged = re.sub(
                r"@yield\(\s*['\"]([^'\"]+)['\"](?:\s*,\s*['\"]([^'\"]*)['\"])?\s*\)",
                lambda m: sections.get(m.group(1), m.group(2) or ""),
                layout_raw,
            )
            tpl = merged
        else:
            tpl = "\n".join(sections.values()) or tpl_body

    def _rep_include(m: re.Match[str]) -> str:
        rel = m.group(1).replace(".", "/") + ".blade.php"
        inc_path = (views_dir / rel).resolve()
        if _is_within_dir(inc_path, views_dir) and inc_path.is_file():
            return _compile_blade_text(inc_path.read_text(encoding="utf-8", errors="ignore"), views_dir, ctx, depth + 1)
        return ""

    tpl = re.sub(r"@include\(\s*['\"]([^'\"]+)['\"]\s*\)", _rep_include, tpl)
    tpl = tpl.replace("@csrf", '<input type="hidden" name="_token" value="ws_laravel_csrf" />')

    def _rep_foreach(m: re.Match[str]) -> str:
        arr_expr, var_name, inner = m.group(1), m.group(2), m.group(3)
        items = _resolve_dot(arr_expr)
        if not isinstance(items, (list, tuple)):
            return ""
        chunks = []
        for item in items:
            sub_ctx = dict(ctx)
            sub_ctx[var_name] = item
            chunks.append(_compile_blade_text(inner, views_dir, sub_ctx, depth + 1))
        return "".join(chunks)

    tpl = re.sub(
        r"@foreach\s*\(\s*\$([a-zA-Z0-9_.\[\]'\"]+)\s+as\s+\$([a-zA-Z0-9_]+)\s*\)(.*?)@endforeach",
        _rep_foreach,
        tpl,
        flags=re.DOTALL,
    )

    def _rep_if(m: re.Match[str]) -> str:
        cond_expr, body = m.group(1), m.group(2)
        val = _resolve_dot(cond_expr)
        t_part, f_part = body.split("@else", 1) if "@else" in body else (body, "")
        return _compile_blade_text(t_part if bool(val) else f_part, views_dir, ctx, depth + 1)

    tpl = re.sub(
        r"@if\s*\(\s*\$([a-zA-Z0-9_.\[\]'\"]+)\s*\)(.*?)@endif",
        _rep_if,
        tpl,
        flags=re.DOTALL,
    )

    tpl = re.sub(r"\{\{\s*\$([^}]+?)\s*\}\}", lambda m: esc_html(str(_resolve_dot(m.group(1)))), tpl)
    tpl = re.sub(r"\{!!\s*\$([^}]+?)\s*!!\}", lambda m: str(_resolve_dot(m.group(1))), tpl)
    tpl = re.sub(r"\{\{--.*?--\}\}", "", tpl, flags=re.DOTALL)
    return tpl


def _extract_laravel_routes(route_file: Path, prefix: str = "") -> list[dict[str, Any]]:
    if not route_file.is_file():
        return []
    text = route_file.read_text(encoding="utf-8", errors="ignore")
    routes: list[dict[str, Any]] = []

    for m in re.finditer(r"Route::view\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"]", text):
        rpath = (prefix + "/" + m.group(1).lstrip("/")).rstrip("/") or "/"
        routes.append({"method": "GET", "path": rpath, "kind": "view", "target": m.group(2)})

    block_pat = re.compile(
        r"Route::(get|post|put|delete|any)\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*function\s*\([^)]*\)\s*\{(.*?)\}\s*\)\s*;",
        flags=re.DOTALL | re.IGNORECASE,
    )
    for m in block_pat.finditer(text):
        rmethod = m.group(1).upper()
        rpath = (prefix + "/" + m.group(2).lstrip("/")).rstrip("/") or "/"
        body = m.group(3)
        vm = re.search(r"view\s*\(\s*['\"]([^'\"]+)['\"]", body)
        jm = re.search(r"response\s*\(\s*\)\s*->\s*json\s*\(\s*(\[.*?\])\s*\)", body, flags=re.DOTALL)
        sm = re.search(r"return\s+['\"]([^'\"]*)['\"]\s*;", body)
        if vm:
            routes.append({"method": rmethod, "path": rpath, "kind": "view", "target": vm.group(1)})
        elif jm:
            routes.append({"method": rmethod, "path": rpath, "kind": "json", "target": jm.group(1)})
        elif sm:
            routes.append({"method": rmethod, "path": rpath, "kind": "text", "target": sm.group(1)})
        else:
            routes.append({"method": rmethod, "path": rpath, "kind": "view", "target": "welcome"})
    return routes


def _php_array_to_json(raw: str) -> Any:
    cleaned = raw.strip()
    if cleaned.startswith("[") and cleaned.endswith("]"):
        inner = cleaned[1:-1]
        if "=>" in inner:
            pairs = {}
            for part in re.findall(r"['\"]([^'\"]+)['\"]\s*=>\s*['\"]([^'\"]*)['\"]", inner):
                pairs[part[0]] = part[1]
            return pairs
    return {"raw": raw}


def _dispatch_laravel_app(
    app_dir: Path,
    slug: str,
    name: str,
    method: str,
    subpath: str,
    query: dict[str, Any],
    form: dict[str, Any],
    current_user: Optional[dict[str, Any]],
    mount_base: str | None = None,
    doc_root: str = "",
) -> tuple[int, str, bytes | str, dict[str, str]]:
    clean_doc = _safe_doc_root_rel(doc_root) or "public"
    pub_dir = (app_dir / clean_doc).resolve()
    if not _is_within_dir(pub_dir, app_dir):
        pub_dir = (app_dir / "public").resolve()
    from ws_includes.source_guard import is_protected_source_path

    clean_sub = subpath.lstrip("/")
    if clean_sub and is_protected_source_path(clean_sub):
        return 403, "text/plain; charset=utf-8", "403 Forbidden: Raw source or configuration files cannot be downloaded.", {"Cache-Control": "no-store"}
    if clean_sub and pub_dir.is_dir():
        static_file = (pub_dir / clean_sub).resolve()
        if _is_within_dir(static_file, pub_dir) and static_file.is_file() and static_file.suffix != ".php":
            ctype, _ = mimetypes.guess_type(str(static_file))
            return 200, ctype or "application/octet-stream", static_file.read_bytes(), {"Cache-Control": "public, max-age=3600"}

    norm_sub = "/" + clean_sub if clean_sub else "/"
    routes = _extract_laravel_routes(app_dir / "routes" / "web.php") + _extract_laravel_routes(app_dir / "routes" / "api.php", prefix="/api")

    matched = None
    for r in routes:
        if r["path"] == norm_sub and r["method"] in (method.upper(), "ANY"):
            matched = r
            break

    if not matched and norm_sub == "/api/health":
        return 200, "application/json; charset=utf-8", json.dumps({"ok": True, "app": name, "framework": "laravel-bridge"}), {}

    if not matched and norm_sub == "/":
        matched = {"method": "GET", "path": "/", "kind": "view", "target": "welcome"}

    if not matched:
        return 404, "text/html; charset=utf-8", f"<h1>404 Not Found</h1><p>Laravel Route <code>{esc_html(norm_sub)}</code> not found in <strong>{esc_html(name)}</strong>.</p>", {}

    if matched["kind"] == "json":
        return 200, "application/json; charset=utf-8", json.dumps(_php_array_to_json(matched["target"])), {}

    if matched["kind"] == "text":
        return 200, "text/html; charset=utf-8", matched["target"], {}

    views_dir = (app_dir / "resources" / "views").resolve()
    view_rel = matched["target"].replace(".", "/") + ".blade.php"
    view_path = (views_dir / view_rel).resolve()
    if not _is_within_dir(view_path, views_dir) or not view_path.is_file():
        return 404, "text/html; charset=utf-8", f"<h1>View Not Found</h1><p>Missing Blade template <code>{esc_html(view_rel)}</code>.</p>", {}

    p = ws_config.WS_TABLE_PREFIX
    posts = wsdb.query(f"SELECT ID, post_title, post_date, post_status FROM {p}posts WHERE post_status = 'publish' ORDER BY ID DESC LIMIT 10")
    cols = list_collections()
    resolved_base = f"/apps/{slug}" if mount_base is None else mount_base
    ctx = {
        "appName": name,
        "appUrl": resolved_base or "/",
        "baseUrl": resolved_base,
        "user": current_user or {},
        "posts": posts,
        "postsCount": len(posts),
        "collections": cols,
        "collectionsCount": len(cols),
        "env": _read_app_env(app_dir),
    }
    html = _compile_blade_text(view_path.read_text(encoding="utf-8", errors="ignore"), views_dir, ctx)
    return 200, "text/html; charset=utf-8", html, {}


def _dispatch_python_app(
    app_dir: Path,
    slug: str,
    name: str,
    method: str,
    subpath: str,
    query: dict[str, Any],
    form: dict[str, Any],
    json_body: dict[str, Any] | None,
    current_user: Optional[dict[str, Any]],
) -> tuple[int, str, bytes | str, dict[str, str]]:
    entry = app_dir / "app.py"
    if not entry.is_file():
        entry = app_dir / "main.py"
    if not entry.is_file():
        return 500, "text/plain; charset=utf-8", "Missing app.py or main.py entrypoint.", {}

    mod_name = f"ws_mounted_app_{slug.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(mod_name, str(entry))
    if not spec or not spec.loader:
        return 500, "text/plain; charset=utf-8", "Could not load Python app module.", {}
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    handler = getattr(mod, "handle_request", None)
    if not callable(handler):
        return 500, "text/plain; charset=utf-8", "app.py must define handle_request(ctx).", {}

    ctx = {
        "method": method,
        "subpath": "/" + subpath.lstrip("/") if subpath else "/",
        "query": query,
        "form": form,
        "json_body": json_body,
        "user": current_user,
        "env": _read_app_env(app_dir),
        "db": wsdb,
        "table_prefix": ws_config.WS_TABLE_PREFIX,
        "get_option": get_option,
        "list_collections": list_collections,
        "get_records": list_collection_records,
        "insert_record": insert_collection_record,
    }
    res = handler(ctx)
    if isinstance(res, tuple) and len(res) >= 3:
        status = int(res[0])
        ctype = str(res[1])
        body = res[2]
        headers = res[3] if len(res) > 3 and isinstance(res[3], dict) else {}
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        return status, ctype, body, headers
    if isinstance(res, (dict, list)):
        return 200, "application/json; charset=utf-8", json.dumps(res), {}
    return 200, "text/html; charset=utf-8", str(res), {}


def _dispatch_spa_app(app_dir: Path, subpath: str, doc_root: str = "") -> tuple[int, str, bytes | str, dict[str, str]]:
    from ws_includes.source_guard import is_protected_source_path

    req_rel = subpath.lstrip("/")
    if req_rel and is_protected_source_path(req_rel):
        return 403, "text/plain; charset=utf-8", "403 Forbidden: Raw source or configuration files cannot be downloaded.", {"Cache-Control": "no-store"}

    clean_doc = _safe_doc_root_rel(doc_root)
    web_root: Path | None = None
    if clean_doc:
        cand_root = (app_dir / clean_doc).resolve()
        if _is_within_dir(cand_root, app_dir) and cand_root.is_dir():
            web_root = cand_root
    if web_root is None:
        web_root = next((app_dir / d for d in ("dist", "build", "public") if (app_dir / d / "index.html").is_file()), app_dir).resolve()
    rel = req_rel or "index.html"
    target = (web_root / rel).resolve()
    if not _is_within_dir(target, web_root) or not target.is_file():
        target = (web_root / "index.html").resolve()
    if _is_within_dir(target, web_root) and target.is_file():
        try:
            target_rel = target.relative_to(web_root).as_posix()
        except Exception:
            target_rel = target.name
        if is_protected_source_path(target_rel):
            return 403, "text/plain; charset=utf-8", "403 Forbidden: Raw source or configuration files cannot be downloaded.", {"Cache-Control": "no-store"}
        ext = target.suffix.lower()
        ctype, _ = mimetypes.guess_type(str(target))
        if ext == ".webmanifest":
            ctype = "application/manifest+json; charset=utf-8"
        elif ext == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif ext == ".css":
            ctype = "text/css; charset=utf-8"
        return 200, ctype or "text/html; charset=utf-8", target.read_bytes(), {}
    return 404, "text/plain; charset=utf-8", "App index.html not found.", {}


def dispatch_studio_request(
    slug: str,
    subpath: str,
    method: str,
    query: dict[str, Any],
    form: dict[str, Any],
    json_body: dict[str, Any] | None,
    current_user: Optional[dict[str, Any]],
    req_headers: dict[str, str] | None = None,
    mount_base: str | None = None,
    doc_root: str = "",
) -> tuple[int, str, bytes | str, dict[str, str]]:
    """Unified runtime dispatcher for `/apps/<slug>/*`, subdomain bindings, and homepage-mounted Studio apps."""
    ensure_demo_android_app()
    slug = _safe_app_slug(slug)
    meta = _get_apps_meta().get(slug, {})
    app_dir = _resolve_app_dir(slug, meta)
    if not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return 404, "text/html; charset=utf-8", f"<h1>404 App Not Found</h1><p>No app mounted at <code>/apps/{esc_html(slug)}</code>.</p>", {}

    if meta.get("status") == "paused":
        return 503, "text/html; charset=utf-8", f"<h1>App Paused</h1><p><strong>{esc_html(slug)}</strong> is currently paused in Workshop Studio.</p>", {}

    eff_doc_root = _safe_doc_root_rel(doc_root) or _safe_doc_root_rel(str(meta.get("doc_root", "") or ""))

    # 1. If a managed Node.js / Vite / PHP / Python server is running on an internal port, reverse proxy cleanly
    pid = int(meta.get("pid", 0) or 0)
    port = int(meta.get("proxy_port", 0) or 0)
    if pid and _is_pid_running(pid) and 3201 <= port <= 3999:
        proxied = _proxy_to_app_port(port, subpath, method, query, form, json_body, req_headers)
        if proxied is not None:
            return proxied

    fw = meta.get("framework") or detect_framework(app_dir)

    # 2. For Node.js server projects not yet booted, start on demand cleanly if node binary is installed
    if fw == "nodejs" and (app_dir / "server.js").is_file() and shutil.which("node"):
        ok_s, _ = start_app_service(slug)
        if ok_s:
            meta2 = _get_apps_meta().get(slug, {})
            port2 = int(meta2.get("proxy_port", 0) or 0)
            if 3201 <= port2 <= 3999:
                proxied = _proxy_to_app_port(port2, subpath, method, query, form, json_body, req_headers)
                if proxied is not None:
                    return proxied

    # 3. Framework-native runtime dispatch
    if fw == "laravel":
        return _dispatch_laravel_app(app_dir, slug, meta.get("name", slug), method, subpath, query, form, current_user, mount_base=mount_base, doc_root=eff_doc_root)
    if fw == "python":
        return _dispatch_python_app(app_dir, slug, meta.get("name", slug), method, subpath, query, form, json_body, current_user)
    return _dispatch_spa_app(app_dir, subpath, doc_root=eff_doc_root)


def dispatch_mounted_app(
    method: str,
    path: str,
    query: dict[str, Any],
    form: dict[str, Any],
    json_body: dict[str, Any] | None,
    current_user: Optional[dict[str, Any]],
    req_headers: dict[str, str] | None = None,
) -> tuple[int, str, bytes | str, dict[str, str]]:
    """Dispatch HTTP request to `/apps/<slug>/...`."""
    rest = path[len("/apps/"):] if path.startswith("/apps/") else ""
    parts = rest.split("/", 1)
    slug = _safe_app_slug(parts[0])
    subpath = "/" + parts[1] if len(parts) > 1 else "/"
    return dispatch_studio_request(
        slug,
        subpath,
        method,
        query,
        form,
        json_body,
        current_user,
        req_headers=req_headers,
        mount_base=f"/apps/{slug}",
    )


def studio_homepage_redirect_or_serve(
    path: str,
    method: str,
    query: dict[str, Any],
    form: dict[str, Any],
    json_body: dict[str, Any] | None,
    current_user: Optional[dict[str, Any]],
    req_headers: dict[str, str] | None = None,
) -> Optional[tuple[int, str, bytes | str, dict[str, str]]]:
    """
    Intercept `/` (and optionally subpaths in `serve` mode) when Homepage Studio routing is enabled.
    Never intercepts reserved admin/login/api paths (already handled earlier in urls.py).
    """
    ensure_demo_android_app()
    routing = get_studio_routing()
    action = routing["homepage_action"]
    slug = routing["homepage_app"]
    if action == "none" or not slug:
        return None

    meta = _get_apps_meta().get(slug, {})
    app_dir = _resolve_app_dir(slug, meta)
    if meta.get("status") == "paused" or not _is_within_dir(app_dir, apps_root()) or not app_dir.is_dir():
        return None

    if action == "redirect":
        if path != "/":
            return None
        target = routing["custom_redirect_url"] or f"/apps/{slug}/"
        return 302, "text/html", "", {"Location": target, "Cache-Control": "no-cache"}

    if action == "redirect_subdomain":
        if path != "/":
            return None
        doms = meta.get("domains") or []
        sub = _normalize_domain(str(doms[0])) if doms else f"{slug}.{routing['preview_base_domain']}"
        return 302, "text/html", "", {"Location": f"/?ws_app_host={quote(sub)}", "Cache-Control": "no-cache"}

    if action == "serve":
        if path == "/":
            return dispatch_studio_request(
                slug,
                "/",
                method,
                query,
                form,
                json_body,
                current_user,
                req_headers=req_headers,
                mount_base="",
            )
    return None


# ---------------------------------------------------------------------------
# Headless BaaS: Collections, Records, Scoped API Keys & Webhooks
# ---------------------------------------------------------------------------

def list_collections() -> list[dict[str, Any]]:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    rows = wsdb.query(f"SELECT id, slug, label, schema_json, public_read, created_at FROM {p}app_collections ORDER BY id DESC")
    for r in rows:
        try:
            r["fields"] = json.loads(r.get("schema_json") or "[]")
        except Exception:
            r["fields"] = []
        r["record_count"] = wsdb.get_var(f"SELECT COUNT(*) FROM {p}app_records WHERE collection_slug = ?", (r["slug"],)) or 0
    return rows


def create_collection(slug: str, label: str, fields: list[dict[str, str]], public_read: bool = False) -> tuple[bool, str]:
    _ensure_tables()
    clean_slug = _safe_app_slug(slug or label)
    clean_label = (label or clean_slug).strip()
    p = ws_config.WS_TABLE_PREFIX
    existing = wsdb.get_row(f"SELECT id FROM {p}app_collections WHERE slug = ?", (clean_slug,))
    if existing:
        wsdb.execute(
            f"UPDATE {p}app_collections SET label = ?, schema_json = ?, public_read = ? WHERE slug = ?",
            (clean_label, json.dumps(fields), 1 if public_read else 0, clean_slug),
        )
        return True, f"Updated data collection '{clean_slug}'."
    wsdb.execute(
        f"INSERT INTO {p}app_collections (slug, label, schema_json, public_read, created_at) VALUES (?, ?, ?, ?, ?)",
        (clean_slug, clean_label, json.dumps(fields), 1 if public_read else 0, now_iso()),
    )
    return True, f"Created BaaS data collection '{clean_slug}' with REST API /ws-json/app/v1/collections/{clean_slug}."


def delete_collection(slug: str) -> tuple[bool, str]:
    _ensure_tables()
    clean_slug = _safe_app_slug(slug)
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}app_records WHERE collection_slug = ?", (clean_slug,))
    wsdb.execute(f"DELETE FROM {p}app_collections WHERE slug = ?", (clean_slug,))
    return True, f"Deleted collection '{clean_slug}' and its records."


def list_collection_records(slug: str, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    rows = wsdb.query(
        f"SELECT id, collection_slug, data_json, owner_id, created_at, updated_at FROM {p}app_records WHERE collection_slug = ? ORDER BY id DESC LIMIT ? OFFSET ?",
        (_safe_app_slug(slug), limit, offset),
    )
    out = []
    for r in rows:
        try:
            payload = json.loads(r["data_json"] or "{}")
        except Exception:
            payload = {}
        out.append({"id": r["id"], "collection": r["collection_slug"], "data": payload, "owner_id": r["owner_id"], "created_at": r["created_at"], "updated_at": r["updated_at"]})
    return out


def insert_collection_record(slug: str, data: dict[str, Any], owner_id: int = 0) -> int:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    now = now_iso()
    rid = wsdb.execute(
        f"INSERT INTO {p}app_records (collection_slug, data_json, owner_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
        (_safe_app_slug(slug), json.dumps(data), owner_id, now, now),
    )
    _dispatch_webhooks("collection.record.created", {"collection": slug, "id": rid, "data": data})
    return rid


def update_collection_record(slug: str, record_id: int, data: dict[str, Any]) -> bool:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    cnt = wsdb.update(
        f"UPDATE {p}app_records SET data_json = ?, updated_at = ? WHERE id = ? AND collection_slug = ?",
        (json.dumps(data), now_iso(), record_id, _safe_app_slug(slug)),
    )
    return cnt > 0


def delete_collection_record(slug: str, record_id: int) -> bool:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    cnt = wsdb.update(
        f"DELETE FROM {p}app_records WHERE id = ? AND collection_slug = ?",
        (record_id, _safe_app_slug(slug)),
    )
    return cnt > 0


def create_app_api_key(name: str, user_id: int, scopes: str = "read,write") -> tuple[str, str]:
    _ensure_tables()
    raw_secret = "wsapp_" + secrets.token_urlsafe(24)
    key_prefix = raw_secret[:12] + "..."
    key_hash = hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(
        f"INSERT INTO {p}app_keys (name, key_prefix, key_hash, scopes, user_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        ((name or "External App").strip(), key_prefix, key_hash, scopes, user_id, now_iso()),
    )
    return raw_secret, key_prefix


def list_app_api_keys() -> list[dict[str, Any]]:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(f"SELECT id, name, key_prefix, scopes, user_id, created_at, last_used FROM {p}app_keys ORDER BY id DESC")


def revoke_app_api_key(key_id: int) -> None:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}app_keys WHERE id = ?", (key_id,))


def verify_app_api_key(req_headers: dict[str, str] | None) -> Optional[dict[str, Any]]:
    if not req_headers:
        return None
    token = req_headers.get("x-workshop-key", "").strip()
    if not token:
        auth_h = req_headers.get("authorization", "").strip()
        if auth_h.lower().startswith("bearer wsapp_"):
            token = auth_h[7:].strip()
    if not token:
        return None
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    key_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    row = wsdb.get_row(f"SELECT id, name, scopes, user_id FROM {p}app_keys WHERE key_hash = ?", (key_hash,))
    if not row:
        return None
    wsdb.execute(f"UPDATE {p}app_keys SET last_used = ? WHERE id = ?", (now_iso(), row["id"]))
    user = wsdb.get_row(f"SELECT ID, user_login, user_role, display_name FROM {p}users WHERE ID = ?", (row["user_id"],))
    return {"key_id": row["id"], "scopes": row["scopes"], "user": user}


def list_webhooks() -> list[dict[str, Any]]:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(f"SELECT id, event_name, target_url, active, created_at FROM {p}app_webhooks ORDER BY id DESC")


def add_webhook(event_name: str, target_url: str, secret: str = "") -> tuple[bool, str]:
    ok, err = validate_webhook_url(target_url)
    if not ok:
        return False, err
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(
        f"INSERT INTO {p}app_webhooks (event_name, target_url, secret, active, created_at) VALUES (?, ?, ?, 1, ?)",
        ((event_name or "*").strip(), target_url.strip(), secret.strip(), now_iso()),
    )
    return True, "Webhook registered."


def delete_webhook(hook_id: int) -> None:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}app_webhooks WHERE id = ?", (hook_id,))


def _dispatch_webhooks(event_name: str, payload: dict[str, Any]) -> None:
    try:
        hooks = [h for h in list_webhooks() if h["active"] and h["event_name"] in ("*", event_name)]
        if not hooks:
            return
        body = json.dumps({"event": event_name, "timestamp": now_iso(), "payload": payload}).encode("utf-8")
        for h in hooks:
            ok, _ = validate_webhook_url(h["target_url"])
            if not ok:
                continue
            req = urllib.request.Request(
                h["target_url"],
                data=body,
                headers={"Content-Type": "application/json", "X-Workshop-Event": event_name},
                method="POST",
            )
            try:
                urllib.request.urlopen(req, timeout=2.5)
            except Exception:
                pass
    except Exception:
        pass


def handle_baas_api(
    method: str,
    path: str,
    query: dict[str, str],
    body_data: dict[str, Any] | None,
    current_user: Optional[dict[str, Any]],
    req_headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle `/ws-json/app/v1/*` Headless BaaS & Multi-App Backend Gateway requests."""
    _ensure_tables()
    ensure_demo_android_app()
    api_auth = verify_app_api_key(req_headers)
    rest_user = current_user or (api_auth["user"] if api_auth else None)
    if not rest_user and req_headers and req_headers.get("authorization"):
        rest_user = authenticate_rest_header(req_headers["authorization"])

    sub = path[len("/ws-json/app/v1"):] if path.startswith("/ws-json/app/v1") else "/"
    sub = sub.rstrip("/") or "/"

    if sub == "/":
        return 200, {
            "service": "Workshop Headless BaaS & Studio Runtime Gateway",
            "version": "1.1.0",
            "collections": [c["slug"] for c in list_collections()],
            "mounted_apps": [a["slug"] for a in list_mounted_apps()],
            "routing": get_studio_routing(),
            "endpoints": [
                "/ws-json/app/v1/collections",
                "/ws-json/app/v1/collections/<slug>",
                "/ws-json/app/v1/apps",
            ],
        }

    if sub == "/apps":
        return 200, {"items": list_mounted_apps()}

    parts = [p for p in sub.strip("/").split("/") if p]
    if parts[0] == "collections":
        if len(parts) == 1:
            if method == "GET":
                return 200, {"items": list_collections()}
            if method == "POST":
                if not rest_user:
                    return 401, {"code": "unauthorized", "message": "API Key or Admin authentication required."}
                data = body_data or {}
                ok, msg = create_collection(
                    str(data.get("slug", "")),
                    str(data.get("label", "")),
                    data.get("fields", []),
                    bool(data.get("public_read", False)),
                )
                return (201 if ok else 400), {"ok": ok, "message": msg}

        col_slug = _safe_app_slug(parts[1])
        p = ws_config.WS_TABLE_PREFIX
        col = wsdb.get_row(f"SELECT * FROM {p}app_collections WHERE slug = ?", (col_slug,))
        if not col:
            return 404, {"code": "collection_not_found", "message": f"Collection '{col_slug}' does not exist."}

        record_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None

        if method == "GET":
            if not col["public_read"] and not rest_user:
                return 401, {"code": "unauthorized", "message": "Authentication required for private collection."}
            limit = min(int(query.get("limit", "50")), 200)
            offset = max(int(query.get("offset", "0")), 0)
            items = list_collection_records(col_slug, limit=limit, offset=offset)
            if record_id is not None:
                match = next((it for it in items if it["id"] == record_id), None)
                return (200, match) if match else (404, {"code": "not_found", "message": "Record not found."})
            return 200, {"collection": col_slug, "items": items}

        if not rest_user:
            return 401, {"code": "unauthorized", "message": "API Key or session authentication required for writes."}

        if method == "POST":
            payload = body_data if isinstance(body_data, dict) else {}
            rid = insert_collection_record(col_slug, payload, rest_user.get("ID", 0) if rest_user else 0)
            return 201, {"id": rid, "collection": col_slug, "data": payload}

        if method in ("PUT", "PATCH") and record_id is not None:
            payload = body_data if isinstance(body_data, dict) else {}
            ok = update_collection_record(col_slug, record_id, payload)
            return (200, {"updated": True, "id": record_id}) if ok else (404, {"code": "not_found", "message": "Record not found."})

        if method == "DELETE" and record_id is not None:
            ok = delete_collection_record(col_slug, record_id)
            return (200, {"deleted": True, "id": record_id}) if ok else (404, {"code": "not_found", "message": "Record not found."})

    return 404, {"code": "not_found", "message": f"Unknown BaaS endpoint: {path}"}
