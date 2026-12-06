"""
Workshop cPanel-Style public_html File Manager & Web Root Engine (`ws_admin/views_public_html.py`).

Provides a complete backend-managed `public_html` document root just like cPanel:
- Browse nested subdirectories with breadcrumb navigation
- Create new files (with optional HTML5/PHP/CSS/JS/.htaccess starter templates) & folders
- Edit any text/code file directly in the integrated code editor
- Multi-file & ZIP archive upload with ZipSlip-safe extraction & ZIP compression
- Rename, Move, Copy, Chmod permissions, Download, Live Preview, and Delete
- Full Web Root & Domain URL Settings (`hybrid`, `primary_root` on `/`, or `project_root` mount)
- Live HTTP serving engine (`serve_public_html_request`) with index resolution, PHP execution
  (when PHP CLI/CGI is installed, with safe HTML fallback), `.htaccess` directives, and
  cPanel-style Directory Listing (`Options +Indexes`).
"""

from __future__ import annotations

import html as html_lib
import mimetypes
import os
import re
import shutil
import stat
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

import ws_config
from ws_admin.icons import file_type_icon, registrar_icon, tech_icon, ui_icon
from ws_admin.templates import render_admin_shell
from ws_includes.db import get_option, update_option
from ws_includes.domain_manager import (
    DOMAIN_REGISTRARS,
    check_domain_dns_status,
    check_public_ipv4_reachability,
    detect_server_target,
    generate_dns_setup_guide,
    generate_verify_token,
    get_frp_relay_status,
    install_frp_relay_binary,
    is_valid_hostname,
    normalize_hostname,
    normalize_registrar,
    save_frp_relay_config,
    start_frp_relay,
    stop_frp_relay,
)
from ws_includes.formatting import esc_attr, esc_html, esc_url


DEFAULT_PUBLIC_HTML_SETTINGS: dict[str, Any] = {
    "serving_mode": "hybrid",
    "mount_prefix": "/public_html",
    "default_project": "",
    "direct_root_access": False,
    "index_files": "index.html, index.htm, index.php, default.html",
    "directory_listing": False,
    "spa_fallback": False,
    "show_on_homepage": False,
    "auto_extract_zip": True,
    "execute_php": True,
    "domain_bindings": [],
}

RESERVED_CMS_PREFIXES = (
    "/ws-admin",
    "/wp-admin",
    "/ws-json",
    "/wp-json",
    "/ws-login",
    "/wp-login",
    "/ws-signup",
    "/wp-signup",
    "/ws-activate",
    "/wp-activate",
    "/ws-content",
    "/wp-content",
    "/ws-includes",
    "/wp-includes",
    "/apps",
    "/ws-cron",
    "/wp-cron",
)

EDITABLE_EXTENSIONS = {
    ".html", ".htm", ".php", ".phtml", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx",
    ".jsx", ".css", ".scss", ".less", ".json", ".xml", ".svg", ".md", ".txt", ".csv",
    ".env", ".htaccess", ".htpasswd", ".ini", ".conf", ".cfg", ".yml", ".yaml", ".toml",
    ".sql", ".sh", ".bat", ".gitignore", ".log", ".lock", ".vue", ".svelte",
}

EXTRA_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".cjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".wasm": "application/wasm",
    ".xml": "application/xml; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".pdf": "application/pdf",
    ".zip": "application/zip",
    ".apk": "application/vnd.android.package-archive",
}

FILE_TEMPLATES: dict[str, str] = {
    "blank": "",
    "html5": """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>New App Page</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 48px 24px; background: #f8fafc; color: #0f172a; }
    .card { max-width: 720px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 32px; }
  </style>
</head>
<body>
  <div class="card">
    <h1>Hello from public_html</h1>
    <p>Edit this file in Workshop Admin &rarr; Public html.</p>
  </div>
</body>
</html>
""",
    "php": """<?php
$appTitle = "Workshop PHP App";
$serverTime = date("Y-m-d H:i:s");
?>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title><?php echo htmlspecialchars($appTitle); ?></title>
</head>
<body style="font-family:system-ui,sans-serif;padding:40px;max-width:720px;margin:0 auto;">
  <h1><?php echo htmlspecialchars($appTitle); ?></h1>
  <p>Running from <code>public_html</code>. Server time: <?php echo $serverTime; ?></p>
</body>
</html>
""",
    "css": """/* Custom Stylesheet */
:root {
  --bg: #ffffff;
  --ink: #0f172a;
  --accent: #0284c7;
}
body {
  margin: 0;
  font-family: system-ui, -apple-system, sans-serif;
  background: var(--bg);
  color: var(--ink);
}
""",
    "js": """// App Script
document.addEventListener("DOMContentLoaded", () => {
  console.log("public_html app initialized");
});
""",
    "json": """{
  "name": "my-public-html-app",
  "version": "1.0.0",
  "description": "Hosted inside Workshop public_html"
}
""",
    "htaccess": """# public_html Directory Configuration
DirectoryIndex index.html index.htm index.php
Options +Indexes
""",
    "python": """\"\"\"Workshop public_html Python Web App.\"\"\"

def handle_request(ctx):
    return 200, "application/json; charset=utf-8", {
        "ok": True,
        "runtime": "Workshop Python App Runtime",
        "method": ctx["method"],
        "subpath": ctx["subpath"],
    }
""",
    "nodejs": """// Node.js / Express or CGI Backend Script
console.log("Content-Type: application/json; charset=utf-8\\n");
console.log(JSON.stringify({
  ok: true,
  runtime: "Node.js " + process.version,
  method: process.env.REQUEST_METHOD || "GET",
  path: process.env.PATH_INFO || "/",
}, null, 2));
""",
    "typescript": """// TypeScript / Bun Backend Script
console.log("Content-Type: application/json; charset=utf-8\\n");
console.log(JSON.stringify({
  ok: true,
  runtime: "Bun TypeScript Runtime",
  method: process.env.REQUEST_METHOD || "GET",
  path: process.env.PATH_INFO || "/",
}, null, 2));
""",
    "c": """#include <stdio.h>
#include <stdlib.h>

int main(void) {
    printf("Content-Type: text/html; charset=utf-8\\r\\n\\r\\n");
    printf("<h1>Hello from Compiled C inside public_html!</h1>");
    const char *method = getenv("REQUEST_METHOD");
    printf("<p>Request Method: %s</p>", method ? method : "GET");
    return 0;
}
""",
    "cpp": """#include <iostream>
#include <cstdlib>

int main() {
    std::cout << "Content-Type: text/html; charset=utf-8\\r\\n\\r\\n";
    std::cout << "<h1>Hello from Compiled C++ inside public_html!</h1>";
    const char* m = std::getenv("REQUEST_METHOD");
    std::cout << "<p>Method: " << (m ? m : "GET") << "</p>";
    return 0;
}
""",
    "perl": """#!/usr/bin/env perl
print "Content-Type: text/html; charset=utf-8\\r\\n\\r\\n";
print "<h1>Hello from Perl CGI inside public_html!</h1>\\n";
""",
}


def get_public_html_dir() -> Path:
    d = (ws_config.BASE_DIR / "public_html").resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _is_within_dir(target: Path, base: Path) -> bool:
    try:
        target_res = target.resolve()
        base_res = base.resolve()
        return target_res == base_res or str(target_res).startswith(str(base_res) + os.sep)
    except Exception:
        return False


def _clean_rel_path(raw: str) -> tuple[bool, str]:
    cleaned = str(raw or "").replace("\\", "/").strip().strip("/")
    if "\x00" in cleaned:
        return False, ""
    parts = [p for p in cleaned.split("/") if p and p != "."]
    if any(p == ".." for p in parts):
        return False, ""
    return True, "/".join(parts)


def _resolve_pub_path(rel_path: str) -> tuple[bool, Path, str]:
    """Safely resolve a relative path strictly inside public_html."""
    pub = get_public_html_dir()
    ok, rel_clean = _clean_rel_path(rel_path)
    if not ok:
        return False, pub, "Invalid path: directory traversal is not permitted."
    target = (pub / rel_clean).resolve() if rel_clean else pub
    if not _is_within_dir(target, pub):
        return False, pub, "Access denied: path escapes public_html."
    return True, target, rel_clean


def _normalize_mount_prefix(raw: str) -> str:
    val = "/" + str(raw or "").strip().strip("/")
    if val == "/":
        return "/"
    low = val.lower()
    for res in RESERVED_CMS_PREFIXES:
        if low == res or low.startswith(res + "/"):
            return "/public_html"
    return val


def get_public_html_settings() -> dict[str, Any]:
    raw = get_option("ws_public_html_settings", {})
    cfg = dict(DEFAULT_PUBLIC_HTML_SETTINGS)
    if isinstance(raw, dict):
        for k in DEFAULT_PUBLIC_HTML_SETTINGS:
            if k in raw:
                cfg[k] = raw[k]
    if cfg.get("serving_mode") not in ("hybrid", "primary_root", "project_root"):
        cfg["serving_mode"] = "hybrid"
    cfg["mount_prefix"] = _normalize_mount_prefix(str(cfg.get("mount_prefix", "/public_html")))
    ok, clean_proj = _clean_rel_path(str(cfg.get("default_project", "")))
    cfg["default_project"] = clean_proj if ok else ""
    return cfg


def save_public_html_settings(form: dict[str, Any]) -> tuple[bool, str]:
    mode = str(form.get("serving_mode", "hybrid")).strip()
    if mode not in ("hybrid", "primary_root", "project_root"):
        mode = "hybrid"

    mount_raw = str(form.get("mount_prefix", "/public_html")).strip()
    mount_clean = _normalize_mount_prefix(mount_raw)

    proj_raw = str(form.get("default_project", "")).strip()
    ok_p, proj_clean = _clean_rel_path(proj_raw)
    if not ok_p:
        proj_clean = ""

    index_files = str(form.get("index_files", "index.html, index.htm, index.php, default.html")).strip()
    if not index_files:
        index_files = "index.html, index.htm, index.php, default.html"

    existing = get_public_html_settings()
    cfg = {
        "serving_mode": mode,
        "mount_prefix": mount_clean,
        "default_project": proj_clean,
        "direct_root_access": bool(form.get("direct_root_access")),
        "index_files": index_files,
        "directory_listing": bool(form.get("directory_listing")),
        "spa_fallback": bool(form.get("spa_fallback")),
        "show_on_homepage": bool(form.get("show_on_homepage")),
        "auto_extract_zip": bool(form.get("auto_extract_zip")),
        "execute_php": bool(form.get("execute_php")),
        "domain_bindings": existing.get("domain_bindings", []),
    }
    update_option("ws_public_html_settings", cfg)

    site_url = str(form.get("siteurl", "")).strip().rstrip("/")
    if site_url and (site_url.startswith("http://") or site_url.startswith("https://")):
        update_option("siteurl", site_url)
        update_option("home", site_url)

    if "public_server_ip" in form:
        update_option("ws_public_server_ip", str(form.get("public_server_ip", "")).strip())
    if "cloudflare_tunnel_target" in form:
        update_option("ws_cloudflare_tunnel_target", str(form.get("cloudflare_tunnel_target", "")).strip())

    # Clear conflicting Studio global '/' takeover when public_html claims '/'
    if mode == "primary_root" or (mode == "project_root" and mount_clean == "/"):
        st_cfg = get_option("ws_studio_routing", {})
        if isinstance(st_cfg, dict) and st_cfg.get("homepage_action", "none") != "none":
            st_cfg["homepage_action"] = "none"
            update_option("ws_studio_routing", st_cfg)

    return True, "Public html cPanel & URL routing settings saved."


def _normalize_hostname(raw: str) -> str:
    return normalize_hostname(raw)


def _is_valid_hostname(host: str) -> bool:
    return is_valid_hostname(host)


def _safe_doc_root(raw: str) -> str:
    s = str(raw or "").replace("\\", "/").strip().strip("/")
    if not s or s == "." or "\x00" in s:
        return ""
    ok, clean = _clean_rel_path(s)
    if not ok:
        return ""
    if any(part.startswith(".") for part in clean.split("/")):
        return ""
    return clean


def _check_studio_domain_conflict(host: str) -> str:
    apps_meta = get_option("ws_mounted_apps", {})
    if isinstance(apps_meta, dict):
        for slug, info in apps_meta.items():
            if not isinstance(info, dict):
                continue
            doms = {_normalize_hostname(str(d)) for d in (info.get("domains") or [])}
            for rec in (info.get("domain_records") or []):
                if isinstance(rec, dict):
                    doms.add(_normalize_hostname(str(rec.get("host", ""))))
            if host in doms:
                return f"Studio app '{slug}'"
    return ""


def get_domain_bindings() -> list[dict[str, Any]]:
    cfg = get_public_html_settings()
    raw = cfg.get("domain_bindings", [])
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        host = _normalize_hostname(str(item.get("host", "")))
        if not _is_valid_hostname(host):
            continue
        ok_p, proj_clean = _clean_rel_path(str(item.get("project", "")))
        out.append({
            "host": host,
            "project": proj_clean if ok_p else "",
            "doc_root": _safe_doc_root(str(item.get("doc_root", "") or "")),
            "kind": "subdomain" if item.get("kind") == "subdomain" else "domain",
            "registrar": normalize_registrar(str(item.get("registrar", "custom"))),
            "verify_token": str(item.get("verify_token") or generate_verify_token(host)),
            "enabled": bool(item.get("enabled", True)),
        })
    return out


def _save_domain_bindings(bindings: list[dict[str, Any]]) -> None:
    cfg = get_public_html_settings()
    cfg["domain_bindings"] = bindings
    update_option("ws_public_html_settings", cfg)


def add_domain_binding(
    project_rel: str,
    bind_type: str = "subdomain",
    subdomain_prefix: str = "",
    base_domain: str = "",
    custom_domain: str = "",
    include_www: bool = False,
    registrar: str = "custom",
    doc_root: str = "",
) -> tuple[bool, str]:
    ok_p, target_dir, clean_proj = _resolve_pub_path(project_rel)
    if not ok_p or not clean_proj or not target_dir.is_dir():
        return False, "Please select a specific project folder inside public_html (binding root public_html/ is disabled)."

    kind = "subdomain" if str(bind_type).strip() == "subdomain" else "domain"
    hosts_to_add: list[str] = []

    if kind == "subdomain":
        sub_part = _normalize_hostname(subdomain_prefix)
        base_part = _normalize_hostname(base_domain)
        if not sub_part or not base_part:
            return False, "Please provide both a subdomain prefix (e.g. app) and a parent domain."
        full_host = f"{sub_part}.{base_part}"
        if not _is_valid_hostname(full_host):
            return False, f"Invalid subdomain hostname '{full_host}'. Use letters, numbers, and hyphens only."
        hosts_to_add.append(full_host)
    else:
        dom_part = _normalize_hostname(custom_domain)
        if not _is_valid_hostname(dom_part):
            return False, f"Invalid domain name '{custom_domain}'. Example: myapp.com"
        hosts_to_add.append(dom_part)
        if include_www and not dom_part.startswith("www."):
            hosts_to_add.append(f"www.{dom_part}")

    clean_reg = normalize_registrar(registrar)
    clean_doc = _safe_doc_root(doc_root)
    if clean_doc:
        doc_dir = (target_dir / clean_doc).resolve()
        if not _is_within_dir(doc_dir, target_dir) or not doc_dir.is_dir():
            return False, f"Document root subfolder '{clean_doc}' does not exist inside public_html/{clean_proj}."

    for h in hosts_to_add:
        st_conflict = _check_studio_domain_conflict(h)
        if st_conflict:
            return False, f"Domain '{h}' is already bound to {st_conflict}. Remove it there first to avoid conflict."

    bindings = get_domain_bindings()
    by_host = {b["host"]: b for b in bindings}
    for h in hosts_to_add:
        by_host[h] = {
            "host": h,
            "project": clean_proj,
            "doc_root": clean_doc,
            "kind": kind,
            "registrar": clean_reg,
            "verify_token": generate_verify_token(h),
            "enabled": True,
        }
    _save_domain_bindings(list(by_host.values()))
    proj_label = f"public_html/{clean_proj}" if clean_proj else "public_html/"
    if clean_doc:
        proj_label += f"/{clean_doc}"
    reg_lbl = DOMAIN_REGISTRARS[clean_reg]["label"]
    return True, f"Mapped {', '.join(hosts_to_add)} ({reg_lbl}) → {proj_label}."


def update_domain_binding_root(host: str, project_rel: str, doc_root: str = "") -> tuple[bool, str]:
    norm = _normalize_hostname(host)
    ok_p, target_dir, clean_proj = _resolve_pub_path(project_rel)
    if not ok_p or not target_dir.is_dir():
        return False, "Select a valid target project folder inside public_html."
    clean_doc = _safe_doc_root(doc_root)
    if clean_doc:
        doc_dir = (target_dir / clean_doc).resolve()
        if not _is_within_dir(doc_dir, target_dir) or not doc_dir.is_dir():
            return False, f"Document root subfolder '{clean_doc}' does not exist inside public_html/{clean_proj}."

    bindings = get_domain_bindings()
    updated = False
    for b in bindings:
        if b["host"] == norm:
            b["project"] = clean_proj
            b["doc_root"] = clean_doc
            updated = True
            break
    if not updated:
        return False, f"Domain mapping '{norm}' not found."
    _save_domain_bindings(bindings)
    lbl = f"public_html/{clean_proj}" if clean_proj else "public_html/"
    if clean_doc:
        lbl += f"/{clean_doc}"
    return True, f"Changed document root for '{norm}' → {lbl}."


def toggle_domain_binding(host: str) -> tuple[bool, str]:
    norm = _normalize_hostname(host)
    bindings = get_domain_bindings()
    for b in bindings:
        if b["host"] == norm:
            b["enabled"] = not b["enabled"]
            _save_domain_bindings(bindings)
            state = "enabled" if b["enabled"] else "paused"
            return True, f"Domain mapping '{norm}' is now {state}."
    return False, f"Domain mapping '{norm}' not found."


def delete_domain_binding(host: str) -> tuple[bool, str]:
    norm = _normalize_hostname(host)
    bindings = get_domain_bindings()
    new_list = [b for b in bindings if b["host"] != norm]
    if len(new_list) == len(bindings):
        return False, f"Domain mapping '{norm}' not found."
    _save_domain_bindings(new_list)
    return True, f"Removed domain mapping '{norm}'."


_DEMO_PUB_SEED_CHECKED = False


def ensure_demo_public_html_project() -> None:
    """Register the default live verification demo project config & preview subdomain once."""
    global _DEMO_PUB_SEED_CHECKED
    if _DEMO_PUB_SEED_CHECKED:
        return
    _DEMO_PUB_SEED_CHECKED = True
    try:
        pub = get_public_html_dir()
        demo_dir = (pub / "demo-live-suite").resolve()
        if not (demo_dir.is_dir() and (demo_dir / "app.py").is_file()):
            return
        from ws_compat.public_html_runtime import get_project_config, save_project_config
        cfg = get_project_config("demo-live-suite")
        if cfg.get("stack", "auto") == "auto":
            save_project_config("demo-live-suite", {"stack": "python", "entry_file": "app.py"})

        bindings = get_domain_bindings()
        if not any(b.get("host") == "demo.workshop.local" for b in bindings):
            if not _check_studio_domain_conflict("demo.workshop.local"):
                add_domain_binding(
                    "demo-live-suite",
                    bind_type="subdomain",
                    subdomain_prefix="demo",
                    base_domain="workshop.local",
                    registrar="custom",
                    doc_root="",
                )
    except Exception:
        pass


def match_domain_binding(
    req_headers: dict[str, str] | None,
    query: dict[str, str] | None = None,
) -> dict[str, Any] | None:
    ensure_demo_public_html_project()
    q = query or {}
    override_host = _normalize_hostname(str(q.get("ws_pub_host") or q.get("ws_domain") or ""))
    header_host = ""
    if req_headers:
        raw_host = req_headers.get("x-workshop-host") or req_headers.get("x-forwarded-host") or req_headers.get("host") or ""
        if "," in raw_host:
            raw_host = raw_host.split(",", 1)[0]
        header_host = _normalize_hostname(raw_host)

    candidates = [c for c in (override_host, header_host) if c]
    if not candidates:
        return None

    bindings = get_domain_bindings()
    for cand in candidates:
        for b in bindings:
            if b.get("enabled") and b["host"] == cand:
                proj = b.get("project", "")
                if not proj or public_html_path_exists(proj) or proj == "":
                    out = dict(b)
                    out["exact"] = True
                    return out

        # Wildcard <folder>.workshop.local or <folder>.localhost preview subdomain for public_html
        for suffix in (".workshop.local", ".localhost"):
            if cand.endswith(suffix) and len(cand) > len(suffix):
                sub_part = cand[:-len(suffix)]
                if sub_part and "/" not in sub_part and public_html_path_exists(sub_part):
                    ok_p, t_dir, clean_p = _resolve_pub_path(sub_part)
                    if ok_p and t_dir.is_dir():
                        return {
                            "host": cand,
                            "project": clean_p,
                            "doc_root": "",
                            "kind": "subdomain",
                            "registrar": "custom",
                            "enabled": True,
                            "exact": False,
                        }
    return None


def get_project_live_url(rel_path: str, is_dir: bool = False, cfg: dict[str, Any] | None = None) -> str:
    cfg = cfg or get_public_html_settings()
    ok, rel_clean = _clean_rel_path(rel_path)
    if not ok:
        rel_clean = ""
    mode = cfg.get("serving_mode", "hybrid")
    mount = cfg.get("mount_prefix", "/public_html")
    def_proj = cfg.get("default_project", "")

    encoded = "/".join(quote(p) for p in rel_clean.split("/")) if rel_clean else ""
    suffix = "/" if (is_dir and encoded) else ""

    if mode == "primary_root":
        return f"/{encoded}{suffix}" if encoded else "/"
    if mode == "project_root" and def_proj:
        if rel_clean == def_proj:
            return mount if mount != "/" else "/"
        if rel_clean.startswith(def_proj + "/"):
            sub = rel_clean[len(def_proj) + 1 :]
            sub_enc = "/".join(quote(p) for p in sub.split("/"))
            base = "" if mount == "/" else mount
            return f"{base}/{sub_enc}{suffix}"
        return f"/public_html/{encoded}{suffix}" if encoded else "/public_html/"
    base = "" if mount == "/" else mount
    return f"{base}/{encoded}{suffix}" if encoded else (mount if mount == "/" else f"{mount}/")


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{round(size_bytes / 1024, 1)} KB"
    return f"{round(size_bytes / (1024 * 1024), 2)} MB"


def _is_editable_file(path: Path) -> bool:
    name_low = path.name.lower()
    if name_low.startswith(".") and name_low in (".htaccess", ".env", ".gitignore", ".htpasswd", ".editorconfig"):
        return True
    if path.suffix.lower() in EDITABLE_EXTENSIONS:
        return True
    if not path.suffix and path.stat().st_size <= 512 * 1024:
        try:
            chunk = path.read_bytes()[:2048]
            return b"\x00" not in chunk
        except Exception:
            return False
    return False


# ---------------------------------------------------------------------------
# File Manager Operations (All strictly confined inside BASE_DIR / "public_html")
# ---------------------------------------------------------------------------

def list_directory_entries(rel_dir: str = "") -> tuple[bool, list[dict[str, Any]], str]:
    ok, target_dir, clean_dir = _resolve_pub_path(rel_dir)
    if not ok or not target_dir.is_dir():
        return False, [], "Folder not found inside public_html."

    cfg = get_public_html_settings()
    entries: list[dict[str, Any]] = []
    raw_items = list(target_dir.iterdir())
    # Directories first, then files (case-insensitive)
    raw_items.sort(key=lambda p: (0 if p.is_dir() else 1, p.name.lower()))

    for item in raw_items:
        try:
            st = item.stat()
        except OSError:
            continue
        is_dir = item.is_dir()
        rel_item = f"{clean_dir}/{item.name}" if clean_dir else item.name
        size_bytes = st.st_size if not is_dir else sum(
            f.stat().st_size for f in item.rglob("*") if f.is_file()
        )
        perms = oct(stat.S_IMODE(st.st_mode))[2:].zfill(4)
        mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))
        ext = item.suffix.lower()
        entries.append({
            "name": item.name,
            "rel_path": rel_item,
            "is_dir": is_dir,
            "is_zip": (not is_dir and ext == ".zip"),
            "is_editable": (False if is_dir else _is_editable_file(item)),
            "ext": ext,
            "size_bytes": size_bytes,
            "size_label": _format_size(size_bytes),
            "perms": perms,
            "modified": mtime,
            "live_url": get_project_live_url(rel_item, is_dir=is_dir, cfg=cfg),
            "direct_url": f"/public_html/{'/'.join(quote(p) for p in rel_item.split('/'))}{'/' if is_dir else ''}",
        })
    return True, entries, clean_dir


def list_all_folders() -> list[str]:
    pub = get_public_html_dir()
    folders: list[str] = []
    for p in sorted(pub.rglob("*"), key=lambda x: str(x).lower()):
        if p.is_dir() and not any(part.startswith(".") for part in p.relative_to(pub).parts):
            folders.append(p.relative_to(pub).as_posix())
    return folders


def list_public_html_projects() -> list[dict[str, Any]]:
    """Homepage showcase compatibility helper: lists top-level projects inside public_html."""
    pub = get_public_html_dir()
    cfg = get_public_html_settings()
    projects: list[dict[str, Any]] = []
    for item in sorted(pub.iterdir(), key=lambda x: (0 if x.is_dir() else 1, x.name.lower())):
        if item.name.startswith("."):
            continue
        if item.name.lower() in ("index.php", ".htaccess", "index.html"):
            continue
        if item.is_dir() or item.is_file():
            size = item.stat().st_size if item.is_file() else sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
            is_zip = item.suffix.lower() == ".zip"
            projects.append({
                "name": item.name,
                "is_dir": item.is_dir(),
                "is_zip": is_zip,
                "size_kb": round(size / 1024, 1),
                "path": str(item.relative_to(ws_config.BASE_DIR)),
                "url": get_project_live_url(item.name, is_dir=item.is_dir(), cfg=cfg),
            })
    return projects


def create_folder(rel_dir: str, folder_name: str) -> tuple[bool, str]:
    ok_dir, base_dir, clean_dir = _resolve_pub_path(rel_dir)
    if not ok_dir or not base_dir.is_dir():
        return False, "Parent folder not found."
    fname = str(folder_name or "").strip().strip("/\\")
    if not fname or "/" in fname or "\\" in fname or fname in (".", "..") or "\x00" in fname:
        return False, "Please enter a valid folder name (without slashes)."
    target = (base_dir / fname).resolve()
    if not _is_within_dir(target, get_public_html_dir()):
        return False, "Invalid folder location."
    if target.exists():
        return False, f"Folder '{fname}' already exists."
    target.mkdir(parents=True, exist_ok=False)
    rel_created = f"{clean_dir}/{fname}" if clean_dir else fname
    return True, f"Created folder 'public_html/{rel_created}'."


def create_file(rel_dir: str, file_name: str, content: str = "", template: str = "blank") -> tuple[bool, str]:
    ok_dir, base_dir, clean_dir = _resolve_pub_path(rel_dir)
    if not ok_dir or not base_dir.is_dir():
        return False, "Target folder not found."
    fname = str(file_name or "").strip().strip("/\\")
    if not fname or "/" in fname or "\\" in fname or fname in (".", "..") or "\x00" in fname:
        return False, "Please enter a valid file name (e.g. index.html, app.php, style.css)."
    target = (base_dir / fname).resolve()
    if not _is_within_dir(target, get_public_html_dir()):
        return False, "Invalid file path."
    if target.exists():
        return False, f"File '{fname}' already exists."

    body_text = content
    if not body_text and template in FILE_TEMPLATES:
        body_text = FILE_TEMPLATES[template]
    target.write_text(body_text, encoding="utf-8")
    rel_created = f"{clean_dir}/{fname}" if clean_dir else fname
    return True, f"Created file 'public_html/{rel_created}'."


def create_project_in_folder(
    cur_dir: str,
    folder_name: str,
    stack: str = "html5",
    domain_raw: str = "",
    bind_type: str = "domain",
    registrar: str = "custom",
    doc_root: str = "",
    auto_start: bool = False,
    set_primary_root: bool = False,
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
    """Create a complete runnable multi-stack project inside its own isolated public_html subfolder."""
    clean_rel = str(folder_name or "").replace("\\", "/").strip().strip("/")
    if not clean_rel or ".." in clean_rel.split("/") or "\x00" in clean_rel:
        return False, "Enter a valid folder path (e.g. shop-frontend or clients/shop)."
    rel_full = f"{cur_dir}/{clean_rel}" if cur_dir else clean_rel
    ok_p, proj_dir, proj_rel = _resolve_pub_path(rel_full)
    if not ok_p:
        return False, "Project folder path cannot leave public_html."
    if proj_dir.exists() and any(proj_dir.iterdir()):
        return False, f"Folder 'public_html/{proj_rel}' already exists and is not empty."

    proj_dir.mkdir(parents=True, exist_ok=True)
    proj_slug = re.sub(r"[^a-z0-9_-]", "-", Path(proj_rel).name.lower()).strip("-") or "project"
    proj_title = proj_slug.replace("-", " ").title()
    stack_key = str(stack or "html5").strip().lower()

    if stack_key == "laravel":
        from ws_compat.framework_bridge import _write_laravel_starter
        _write_laravel_starter(proj_dir, proj_slug, proj_title)
        if not doc_root:
            doc_root = ""
    elif stack_key == "react":
        from ws_compat.framework_bridge import _write_react_starter
        _write_react_starter(proj_dir, proj_slug, proj_title)
        if not doc_root:
            doc_root = "dist"
    elif stack_key in ("nodejs", "node"):
        stack_key = "nodejs"
        from ws_compat.framework_bridge import _write_nodejs_starter
        _write_nodejs_starter(proj_dir, proj_slug, proj_title)
    elif stack_key == "python":
        (proj_dir / ".env").write_text(f'APP_NAME="{proj_title}"\nAPP_ENV=production\n', encoding="utf-8")
        (proj_dir / "app.py").write_text(
            f'''"""Workshop public_html Python Project: {proj_title}"""

def handle_request(ctx):
    env_map = ctx.get("env") or {{}}
    db_ready = bool(env_map.get("APP_DB_PATH") or env_map.get("DATABASE_URL"))
    db_engine = env_map.get("DB_CONNECTION", "none")
    if ctx["subpath"] == "/api/info":
        return 200, "application/json; charset=utf-8", {{
            "ok": True,
            "project": {proj_title!r},
            "folder": {proj_rel!r},
            "method": ctx["method"],
            "database_configured": db_ready,
            "db_connection": db_engine,
        }}
    return 200, "text/html; charset=utf-8", f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{esc_html(proj_title)}</title></head>
<body style="font-family:system-ui,sans-serif;max-width:780px;margin:48px auto;padding:0 20px;">
  <h1>{esc_html(proj_title)} (public_html Python Runtime)</h1>
  <p>Folder: <code>public_html/{esc_html(proj_rel)}</code> · Subpath: <code>{{ctx['subpath']}}</code> · Project DB: <strong>{{db_engine.upper() if db_ready else 'Not configured'}}</strong></p>
  <p><a href="./api/info">Check JSON Info</a> · <a href="/ws-admin/database?tab=projects">Manage Project DB</a> · <a href="/ws-admin/public-html">File Manager</a></p>
</body></html>"""
''',
            encoding="utf-8",
        )
    elif stack_key == "php":
        (proj_dir / ".htaccess").write_text("DirectoryIndex index.php index.html\nOptions +Indexes\n", encoding="utf-8")
        (proj_dir / "index.php").write_text(
            FILE_TEMPLATES["php"].replace("Workshop PHP App", proj_title),
            encoding="utf-8",
        )
    else:
        stack_key = "html5"
        (proj_dir / "index.html").write_text(
            f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_html(proj_title)}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 48px 24px; background: #f8fafc; color: #0f172a; }}
    .card {{ max-width: 720px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 32px; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>{esc_html(proj_title)}</h1>
    <p>Isolated HTML5/CSS/JS project hosted in <code>public_html/{esc_html(proj_rel)}</code>.</p>
  </div>
</body>
</html>
""",
            encoding="utf-8",
        )

    from ws_compat.public_html_runtime import save_project_config, start_project_service
    save_project_config(proj_rel, {"stack": "nodejs-spa" if stack_key == "react" else ("static" if stack_key == "html5" else stack_key)})

    extra_notes: list[str] = []
    if auto_db and db_engine != "none":
        try:
            from ws_includes.project_db import create_project_database
            ok_db, msg_db, _ = create_project_database(
                f"pub:{proj_rel}",
                db_engine=db_engine or "sqlite",
                db_filename=db_filename or "app.db",
                initial_table=initial_table or "app_items",
                ext_host=ext_host or "127.0.0.1",
                ext_port=ext_port or "",
                ext_db_name=ext_db_name or "",
                ext_user=ext_user or "",
                ext_password=ext_password or "",
            )
            extra_notes.append(msg_db if ok_db else f"DB note: {msg_db}")
        except Exception:
            pass

    if auto_start and stack_key == "nodejs" and shutil.which("node") and (proj_dir / "server.js").is_file():
        ok_s, msg_s = start_project_service(proj_rel, "node server.js", ensure_db=False)
        if ok_s:
            extra_notes.append(msg_s)

    dom_clean = _normalize_hostname(domain_raw)
    if dom_clean:
        if bind_type == "subdomain" and "." in dom_clean:
            sub_p, base_p = dom_clean.split(".", 1)
            ok_d, msg_d = add_domain_binding(
                proj_rel,
                bind_type="subdomain",
                subdomain_prefix=sub_p,
                base_domain=base_p,
                registrar=registrar,
                doc_root=doc_root,
            )
        else:
            ok_d, msg_d = add_domain_binding(
                proj_rel,
                bind_type="domain",
                custom_domain=dom_clean,
                registrar=registrar,
                doc_root=doc_root,
            )
        extra_notes.append(msg_d if ok_d else f"Domain note: {msg_d}")

    if set_primary_root:
        cfg = get_public_html_settings()
        cfg["serving_mode"] = "project_root"
        cfg["mount_prefix"] = "/"
        cfg["default_project"] = proj_rel
        update_option("ws_public_html_settings", cfg)
        st_cfg = get_option("ws_studio_routing", {})
        if isinstance(st_cfg, dict) and st_cfg.get("homepage_action", "none") != "none":
            st_cfg["homepage_action"] = "none"
            update_option("ws_studio_routing", st_cfg)
        extra_notes.append("Mounted on main domain root (/).")

    tail = (" " + " · ".join(extra_notes)) if extra_notes else ""
    return True, f"Created {stack_key.upper()} project inside 'public_html/{proj_rel}'.{tail}"


def read_file_content(rel_path: str) -> tuple[bool, str, str]:
    ok, target, clean_rel = _resolve_pub_path(rel_path)
    if not ok or not target.is_file():
        return False, "", "File not found."
    try:
        raw = target.read_bytes()
        if b"\x00" in raw[:4096]:
            return False, "", "Binary file cannot be opened in the text code editor. Use Download instead."
        return True, raw.decode("utf-8", errors="replace"), clean_rel
    except Exception as exc:
        return False, "", f"Failed to read file: {exc}"


def save_file_content(rel_path: str, content_str: str) -> tuple[bool, str]:
    ok, target, clean_rel = _resolve_pub_path(rel_path)
    if not ok or not target.is_file():
        return False, "Target file not found."
    try:
        target.write_text(content_str, encoding="utf-8")
        return True, f"Saved changes to 'public_html/{clean_rel}'."
    except Exception as exc:
        return False, f"Could not save file: {exc}"


def extract_zip_file(rel_zip_path: str, dest_rel_dir: str = "", into_subfolder: bool = False) -> tuple[bool, str]:
    ok_z, zip_path, clean_zip = _resolve_pub_path(rel_zip_path)
    if not ok_z or not zip_path.is_file():
        return False, "ZIP archive not found."

    if dest_rel_dir:
        ok_d, dest_dir, clean_dest = _resolve_pub_path(dest_rel_dir)
        if not ok_d:
            return False, "Invalid destination folder."
    else:
        dest_dir = zip_path.parent.resolve()
        clean_dest = str(Path(clean_zip).parent).replace("\\", "/")
        if clean_dest == ".":
            clean_dest = ""

    if into_subfolder:
        sub_name = re.sub(r"[^a-zA-Z0-9._-]", "-", zip_path.stem).strip("-") or "extracted"
        dest_dir = (dest_dir / sub_name).resolve()
        clean_dest = f"{clean_dest}/{sub_name}" if clean_dest else sub_name

    if not _is_within_dir(dest_dir, get_public_html_dir()):
        return False, "Extraction path escaped public_html."
    dest_dir.mkdir(parents=True, exist_ok=True)

    try:
        extracted_count = 0
        total_uncompressed = 0
        max_uncompressed = 128 * 1024 * 1024
        with zipfile.ZipFile(zip_path, "r") as zf:
            for info in zf.infolist():
                if info.filename.startswith("__MACOSX") or info.is_dir():
                    continue
                # Skip symlinks stored inside ZIP
                unix_mode = (info.external_attr >> 16) & 0o170000
                if unix_mode == 0o120000:
                    continue
                rel_member = info.filename.replace("\\", "/").lstrip("/")
                if not rel_member or ".." in Path(rel_member).parts or "\x00" in rel_member:
                    continue
                total_uncompressed += int(info.file_size or 0)
                if total_uncompressed > max_uncompressed:
                    return False, "Archive exceeds 128 MB uncompressed safety limit."
                target_out = (dest_dir / rel_member).resolve()
                if not _is_within_dir(target_out, dest_dir):
                    continue
                target_out.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, open(target_out, "wb") as out:
                    shutil.copyfileobj(src, out)
                extracted_count += 1
        loc_label = f"public_html/{clean_dest}" if clean_dest else "public_html"
        return True, f"Extracted {extracted_count} file(s) from '{zip_path.name}' into '{loc_label}'."
    except zipfile.BadZipFile:
        return False, f"'{zip_path.name}' is not a valid ZIP archive."
    except Exception as exc:
        return False, f"ZIP extraction failed: {exc}"


def compress_to_zip(rel_path: str, zip_name: str = "") -> tuple[bool, str]:
    ok, src_path, clean_rel = _resolve_pub_path(rel_path)
    pub = get_public_html_dir()
    if not ok or not src_path.exists() or src_path == pub:
        return False, "Select a valid file or folder inside public_html to compress."

    raw_name = str(zip_name or "").strip().strip("/\\")
    if not raw_name:
        raw_name = f"{src_path.name}.zip"
    if not raw_name.lower().endswith(".zip"):
        raw_name += ".zip"
    if "/" in raw_name or "\\" in raw_name or ".." in raw_name:
        return False, "Invalid ZIP filename."

    out_zip = (src_path.parent / raw_name).resolve()
    if not _is_within_dir(out_zip, pub):
        return False, "Invalid output path."

    try:
        count = 0
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            if src_path.is_file():
                zf.write(src_path, arcname=src_path.name)
                count = 1
            else:
                for f in src_path.rglob("*"):
                    if f.is_file() and f.resolve() != out_zip:
                        arc = f.relative_to(src_path.parent).as_posix()
                        zf.write(f, arcname=arc)
                        count += 1
        return True, f"Compressed {count} file(s) into '{raw_name}'."
    except Exception as exc:
        return False, f"Compression failed: {exc}"


def rename_or_move_item(rel_path: str, new_target: str) -> tuple[bool, str]:
    ok, src, clean_src = _resolve_pub_path(rel_path)
    pub = get_public_html_dir()
    if not ok or not src.exists() or src == pub:
        return False, "Source item not found."

    raw_new = str(new_target or "").replace("\\", "/").strip()
    if not raw_new or "\x00" in raw_new:
        return False, "Please enter a valid target name or path."

    if "/" in raw_new.strip("/"):
        ok_dest, dest, clean_dest = _resolve_pub_path(raw_new)
        if not ok_dest:
            return False, "Destination path cannot leave public_html."
        # If destination is an existing folder, move item inside that folder
        if dest.is_dir():
            dest = (dest / src.name).resolve()
            clean_dest = f"{clean_dest}/{src.name}" if clean_dest else src.name
    else:
        if raw_new in (".", ".."):
            return False, "Invalid file name."
        dest = (src.parent / raw_new).resolve()
        clean_dest = dest.relative_to(pub).as_posix() if _is_within_dir(dest, pub) else ""

    if not _is_within_dir(dest, pub) or dest == pub:
        return False, "Destination escapes public_html."
    if src == dest:
        return False, "Source and destination are identical."
    if dest.exists():
        return False, f"An item already exists at 'public_html/{clean_dest}'."
    if src.is_dir() and _is_within_dir(dest, src):
        return False, "Cannot move a folder inside itself."

    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    return True, f"Moved/renamed 'public_html/{clean_src}' → 'public_html/{clean_dest}'."


def copy_item(rel_path: str, dest_rel_path: str) -> tuple[bool, str]:
    ok, src, clean_src = _resolve_pub_path(rel_path)
    pub = get_public_html_dir()
    if not ok or not src.exists() or src == pub:
        return False, "Source item not found."

    raw_dest = str(dest_rel_path or "").replace("\\", "/").strip()
    if not raw_dest:
        raw_dest = f"{clean_src}_copy"

    if "/" not in raw_dest.strip("/"):
        dest = (src.parent / raw_dest).resolve()
        clean_dest = dest.relative_to(pub).as_posix() if _is_within_dir(dest, pub) else ""
    else:
        ok_d, dest, clean_dest = _resolve_pub_path(raw_dest)
        if not ok_d:
            return False, "Destination escapes public_html."
        if dest.is_dir():
            dest = (dest / src.name).resolve()
            clean_dest = f"{clean_dest}/{src.name}" if clean_dest else src.name

    if not _is_within_dir(dest, pub) or dest == pub:
        return False, "Destination escapes public_html."
    if dest.exists():
        return False, f"Target 'public_html/{clean_dest}' already exists."
    if src.is_dir() and _is_within_dir(dest, src):
        return False, "Cannot copy a folder inside itself."

    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dest)
    else:
        shutil.copy2(src, dest)
    return True, f"Copied 'public_html/{clean_src}' → 'public_html/{clean_dest}'."


def chmod_item(rel_path: str, mode_str: str) -> tuple[bool, str]:
    ok, target, clean_rel = _resolve_pub_path(rel_path)
    pub = get_public_html_dir()
    if not ok or not target.exists() or target == pub:
        return False, "Target item not found."
    cleaned = str(mode_str or "").strip()
    if not re.fullmatch(r"0?[0-7]{3}", cleaned):
        return False, "Permissions must be a valid 3 or 4 digit octal mode (e.g. 0644, 0755)."
    mode_val = int(cleaned, 8)
    try:
        os.chmod(target, mode_val)
        return True, f"Updated permissions of 'public_html/{clean_rel}' to {oct(mode_val)[2:].zfill(4)}."
    except Exception as exc:
        return False, f"Could not change permissions: {exc}"


def delete_item(rel_path: str) -> tuple[bool, str]:
    ok, target, clean_rel = _resolve_pub_path(rel_path)
    pub = get_public_html_dir()
    if not ok or not target.exists() or target == pub:
        return False, "Item not found or cannot delete public_html root."
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()
    return True, f"Deleted 'public_html/{clean_rel}' permanently."


def _extract_uploaded_items(files: dict[str, Any], field_name: str = "project_file") -> list[dict[str, Any]]:
    item = files.get(field_name)
    if not item or not isinstance(item, dict):
        return []
    if "_multiple" in item and isinstance(item["_multiple"], list):
        return [x for x in item["_multiple"] if isinstance(x, dict) and x.get("filename")]
    if item.get("filename"):
        return [item]
    return []


def upload_files_to_dir(
    rel_dir: str,
    files: dict[str, Any],
    field_name: str = "project_file",
    auto_extract_zip: bool = False,
) -> tuple[bool, str]:
    ok_d, dest_dir, clean_dir = _resolve_pub_path(rel_dir)
    if not ok_d or not dest_dir.is_dir():
        return False, "Upload destination folder does not exist."

    items = _extract_uploaded_items(files, field_name)
    if not items:
        return False, "Please select one or more files or ZIP archives to upload."

    saved_names: list[str] = []
    extract_msgs: list[str] = []
    for fobj in items:
        raw_name = str(fobj.get("filename", "")).replace("\\", "/")
        fname = os.path.basename(raw_name).strip()
        if not fname or fname in (".", "..") or "\x00" in fname:
            continue
        raw_bytes = fobj.get("data") if fobj.get("data") is not None else fobj.get("content", b"")
        if isinstance(raw_bytes, str):
            raw_bytes = raw_bytes.encode("utf-8")
        dest_file = (dest_dir / fname).resolve()
        if not _is_within_dir(dest_file, get_public_html_dir()):
            continue
        dest_file.write_bytes(raw_bytes)
        saved_names.append(fname)

        if auto_extract_zip and fname.lower().endswith(".zip"):
            rel_zip = f"{clean_dir}/{fname}" if clean_dir else fname
            ok_ex, msg_ex = extract_zip_file(rel_zip, dest_rel_dir=clean_dir, into_subfolder=True)
            extract_msgs.append(msg_ex if ok_ex else f"ZIP note: {msg_ex}")

    if not saved_names:
        return False, "No valid files were uploaded."

    loc = f"public_html/{clean_dir}" if clean_dir else "public_html"
    summary = f"Uploaded {len(saved_names)} file(s) ({', '.join(saved_names[:4])}{'...' if len(saved_names) > 4 else ''}) to {loc}."
    if extract_msgs:
        summary += " " + " ".join(extract_msgs)
    return True, summary


# ---------------------------------------------------------------------------
# Web Server Engine: Serves & Executes Files inside public_html
# ---------------------------------------------------------------------------

def _guess_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in EXTRA_MIME_TYPES:
        return EXTRA_MIME_TYPES[ext]
    ctype, _ = mimetypes.guess_type(str(path))
    return ctype or "application/octet-stream"


def _parse_htaccess(folder: Path) -> dict[str, Any]:
    """Read basic cPanel .htaccess directives (DirectoryIndex, Options Indexes)."""
    ht = folder / ".htaccess"
    info: dict[str, Any] = {}
    if not ht.is_file():
        return info
    try:
        for line in ht.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            low = line.lower()
            if low.startswith("directoryindex "):
                parts = [p.strip() for p in line.split()[1:] if p.strip()]
                if parts:
                    info["directory_index"] = parts
            elif "options" in low:
                if "-indexes" in low:
                    info["indexes"] = False
                elif "+indexes" in low:
                    info["indexes"] = True
    except Exception:
        pass
    return info


def _execute_php_file(
    target: Path,
    method: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
) -> tuple[int, str, bytes | str, dict[str, str]]:
    """Execute a PHP file via php-cgi/php CLI if available on the host, with clean HTML fallback."""
    php_bin = shutil.which("php-cgi") or shutil.which("php")
    if php_bin:
        qs = "&".join(
            f"{quote(str(k))}={quote(str(v))}"
            for k, v in query.items()
            if not isinstance(v, list)
        )
        env = dict(os.environ)
        env.update({
            "GATEWAY_INTERFACE": "CGI/1.1",
            "REQUEST_METHOD": method.upper(),
            "SCRIPT_FILENAME": str(target),
            "SCRIPT_NAME": "/" + target.name,
            "QUERY_STRING": qs,
            "REDIRECT_STATUS": "200",
            "SERVER_PROTOCOL": "HTTP/1.1",
        })
        if "host" in req_headers:
            env["HTTP_HOST"] = req_headers["host"]
        stdin_bytes = b""
        if method.upper() == "POST" and form:
            stdin_bytes = "&".join(
                f"{quote(str(k))}={quote(str(v))}" for k, v in form.items() if not isinstance(v, list)
            ).encode("utf-8")
            env["CONTENT_TYPE"] = "application/x-www-form-urlencoded"
            env["CONTENT_LENGTH"] = str(len(stdin_bytes))

        try:
            proc = subprocess.run(
                [php_bin, str(target)],
                input=stdin_bytes,
                capture_output=True,
                cwd=str(target.parent),
                env=env,
                timeout=10,
            )
            out = proc.stdout
            if os.path.basename(php_bin).startswith("php-cgi") and b"\r\n\r\n" in out:
                raw_hdr, body_bytes = out.split(b"\r\n\r\n", 1)
                status = 200
                ctype = "text/html; charset=utf-8"
                extra: dict[str, str] = {}
                for hl in raw_hdr.decode("latin-1", errors="replace").split("\r\n"):
                    if ":" in hl:
                        hk, hv = hl.split(":", 1)
                        hl_low = hk.strip().lower()
                        if hl_low == "status":
                            m = re.match(r"(\d{3})", hv.strip())
                            if m:
                                status = int(m.group(1))
                        elif hl_low == "content-type":
                            ctype = hv.strip()
                        else:
                            extra[hk.strip()] = hv.strip()
                return status, ctype, body_bytes, extra
            return 200, "text/html; charset=utf-8", out, {"Cache-Control": "no-cache"}
        except Exception as exc:
            return 500, "text/plain; charset=utf-8", f"PHP Execution Error: {exc}", {}

    # Safe lightweight fallback when PHP binary is not installed in local preview container
    raw_text = target.read_text(encoding="utf-8", errors="replace")
    rendered = raw_text
    vars_map: dict[str, str] = {}
    for m in re.finditer(r"\$([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*['\"]([^'\"]*)['\"]\s*;", rendered):
        vars_map[m.group(1)] = m.group(2)

    def _eval_php_expr(expr: str) -> str:
        e = expr.strip().rstrip(";").strip()
        if e.startswith("htmlspecialchars(") and e.endswith(")"):
            inner = _eval_php_expr(e[len("htmlspecialchars("):-1])
            return html_lib.escape(inner)
        if e.startswith("date(") and e.endswith(")"):
            return time.strftime("%Y-%m-%d %H:%M:%S")
        if e.startswith("$") and e[1:] in vars_map:
            return vars_map[e[1:]]
        if (e.startswith('"') and e.endswith('"')) or (e.startswith("'") and e.endswith("'")):
            return e[1:-1]
        return ""

    rendered = re.sub(r"<\?=\s*(.*?)\s*\?>", lambda m: _eval_php_expr(m.group(1)), rendered, flags=re.DOTALL)

    def _rep_php_block(m: re.Match[str]) -> str:
        block = m.group(1)
        out_parts: list[str] = []
        for em in re.finditer(r"\b(?:echo|print)\s+([^;]+);", block):
            out_parts.append(_eval_php_expr(em.group(1)))
        return "".join(out_parts)

    rendered = re.sub(r"<\?php\b(.*?)\?>", _rep_php_block, rendered, flags=re.DOTALL | re.IGNORECASE)
    return 200, "text/html; charset=utf-8", rendered, {"Cache-Control": "no-cache"}


def _render_directory_index(folder: Path, display_path: str, base_url_prefix: str) -> str:
    items = sorted(folder.iterdir(), key=lambda p: (0 if p.is_dir() else 1, p.name.lower()))
    clean_display = "/" + display_path.strip("/") if display_path.strip("/") else "/"
    base_href = base_url_prefix.rstrip("/") + "/"
    if base_url_prefix == "/":
        base_href = "/"

    rows = ""
    if clean_display != "/":
        parent_href = "/".join(base_href.rstrip("/").split("/")[:-1]) + "/"
        if not parent_href or parent_href == "":
            parent_href = "/"
        rows += f'<tr><td><a href="{esc_url(parent_href)}">📁 Parent Directory/</a></td><td>—</td><td>—</td></tr>'

    for it in items:
        if it.name.startswith("."):
            continue
        is_d = it.is_dir()
        st = it.stat()
        icon = "📁" if is_d else "📄"
        href = f"{base_href.rstrip('/')}/{quote(it.name)}{'/' if is_d else ''}"
        size_txt = "—" if is_d else _format_size(st.st_size)
        mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))
        rows += f"""
        <tr>
          <td><a href="{esc_url(href)}">{icon} {esc_html(it.name)}{'/' if is_d else ''}</a></td>
          <td class="mono">{esc_html(mtime)}</td>
          <td class="mono">{esc_html(size_txt)}</td>
        </tr>"""

    if not rows:
        rows = '<tr><td colspan="3" style="color:#64748b;padding:24px;text-align:center;">This directory is empty.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Index of {esc_html(clean_display)}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 36px 20px; }}
    .wrap {{ max-width: 920px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; overflow: hidden; }}
    .head {{ padding: 18px 24px; background: #0f172a; color: #fff; display: flex; justify-content: space-between; align-items: center; }}
    .head h1 {{ margin: 0; font-size: 18px; font-weight: 700; }}
    .head a {{ color: #38bdf8; text-decoration: none; font-size: 13px; font-weight: 600; }}
    table {{ width: 100%; border-collapse: collapse; text-align: left; }}
    th {{ background: #f1f5f9; padding: 10px 20px; font-size: 12px; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; border-bottom: 1px solid #e2e8f0; }}
    td {{ padding: 11px 20px; border-bottom: 1px solid #f1f5f9; font-size: 14px; }}
    td a {{ color: #0369a1; text-decoration: none; font-weight: 500; }}
    td a:hover {{ text-decoration: underline; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px; color: #475569; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="head">
      <h1>Index of {esc_html(clean_display)}</h1>
      <a href="/ws-admin/public-html">Manage in Public html ↗</a>
    </div>
    <table>
      <thead><tr><th>Name</th><th>Last Modified</th><th>Size</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </div>
</body>
</html>"""


def public_html_path_exists(subpath: str, base_subdir: str = "") -> bool:
    """Check quickly whether a file or directory exists inside public_html for a given subpath."""
    pub = get_public_html_dir()
    ok_sub, clean_base = _clean_rel_path(base_subdir)
    serve_root = (pub / clean_base).resolve() if (ok_sub and clean_base) else pub
    if not _is_within_dir(serve_root, pub) or not serve_root.is_dir():
        return False
    ok_rel, clean_rel = _clean_rel_path(subpath)
    if not ok_rel or not clean_rel:
        return False
    parts = clean_rel.split("/")
    if any(part.startswith(".") and part != ".well-known" for part in parts):
        return False
    target = (serve_root / clean_rel).resolve()
    return _is_within_dir(target, serve_root) and target.exists()


def serve_public_html_request(
    subpath: str,
    method: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
    raw_request_path: str = "/public_html",
    base_subdir: str = "",
    current_user: dict[str, Any] | None = None,
    doc_root: str = "",
    raw_body: bytes | None = None,
) -> tuple[int, str, bytes | str, dict[str, str]]:
    """Serve static assets, index files, PHP scripts, SPAs, or directory listings from public_html."""
    pub = get_public_html_dir()
    cfg = get_public_html_settings()

    ok_b, clean_base = _clean_rel_path(base_subdir)
    proj_root = (pub / clean_base).resolve() if (ok_b and clean_base) else pub
    if not _is_within_dir(proj_root, pub) or not proj_root.is_dir():
        return 404, "text/html; charset=utf-8", "<h1>404 Not Found</h1><p>Configured public_html project folder does not exist.</p>", {}

    clean_doc = _safe_doc_root(doc_root)
    if clean_doc:
        static_serve_root = (proj_root / clean_doc).resolve()
        if not _is_within_dir(static_serve_root, proj_root) or not static_serve_root.is_dir():
            static_serve_root = proj_root
    else:
        static_serve_root = proj_root

    ok_rel, clean_rel = _clean_rel_path(subpath)
    if not ok_rel:
        return 403, "text/plain; charset=utf-8", "Forbidden", {}

    from ws_compat.public_html_runtime import dispatch_project_folder_runtime

    # Check Project Folder Polyglot Runtime Dispatch (Proxy, Laravel/PHP, Python App, Node SPA)
    if clean_base:
        proj_subpath = "/" + clean_rel if clean_rel else "/"
        rt_res = dispatch_project_folder_runtime(
            proj_root,
            clean_base,
            proj_subpath,
            method,
            query,
            form,
            req_headers,
            current_user=current_user,
            doc_root=clean_doc,
            raw_body=raw_body,
        )
        if rt_res is not None:
            return rt_res
    elif clean_rel:
        # Walk from longest prefix directory down to 1 segment so nested project folders (e.g. clients/shop) run cleanly
        seg_parts = clean_rel.split("/")
        for cut in range(len(seg_parts), 0, -1):
            cand_rel = "/".join(seg_parts[:cut])
            cand_proj = (proj_root / cand_rel).resolve()
            if _is_within_dir(cand_proj, proj_root) and cand_proj.is_dir():
                rest_seg = "/".join(seg_parts[cut:])
                rt_res = dispatch_project_folder_runtime(
                    cand_proj,
                    cand_rel,
                    "/" + rest_seg if rest_seg else "/",
                    method,
                    query,
                    form,
                    req_headers,
                    current_user=current_user,
                    doc_root=clean_doc,
                    raw_body=raw_body,
                )
                if rt_res is not None:
                    return rt_res

    if clean_rel:
        parts = clean_rel.split("/")
        if any(
            (part.startswith(".") and part != ".well-known")
            or part in ("__pycache__", ".venv", "node_modules", ".pylibs")
            for part in parts
        ):
            return 403, "text/plain; charset=utf-8", "403 Forbidden: Access to hidden or internal runtime files is denied.", {}
        if clean_rel.lower().endswith((".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm")):
            return 403, "text/plain; charset=utf-8", "403 Forbidden: Direct download of database files is denied.", {}

    serve_root = static_serve_root
    target = (serve_root / clean_rel).resolve() if clean_rel else serve_root
    if not _is_within_dir(target, serve_root):
        return 403, "text/plain; charset=utf-8", "Forbidden", {}

    if not target.exists():
        # Optional SPA fallback for React / Vue / Angular apps hosted inside public_html
        if cfg.get("spa_fallback") and not Path(clean_rel).suffix:
            spa_index = (serve_root / "index.html").resolve()
            if spa_index.is_file():
                target = spa_index
            else:
                return 404, "text/html; charset=utf-8", f"<h1>404 Not Found</h1><p><code>/{esc_html(clean_rel)}</code> was not found inside public_html.</p>", {}
        else:
            return 404, "text/html; charset=utf-8", f"<h1>404 Not Found</h1><p><code>/{esc_html(clean_rel)}</code> was not found inside public_html.</p>", {}

    if target.is_dir():
        ht_cfg = _parse_htaccess(target)
        idx_list = ht_cfg.get("directory_index") or [
            x.strip() for x in str(cfg.get("index_files", "index.html, index.htm, index.php")).split(",") if x.strip()
        ]
        found_index: Path | None = None
        for idx_name in idx_list:
            cand = (target / idx_name).resolve()
            if _is_within_dir(cand, target) and cand.is_file():
                found_index = cand
                break

        if found_index is not None:
            status, ctype, body, hdrs = _serve_file_object(
                found_index, method, query, form, req_headers, cfg, proj_dir=target
            )
            # Ensure relative CSS/JS/images resolve properly even if URL lacked trailing slash
            if "text/html" in ctype.lower() and raw_request_path != "/" and not raw_request_path.endswith("/"):
                dir_base = raw_request_path.rstrip("/") + "/"
                if isinstance(body, bytes):
                    txt = body.decode("utf-8", errors="replace")
                else:
                    txt = body
                if "<base " not in txt.lower() and "<head" in txt.lower():
                    txt = re.sub(
                        r"(<head\b[^>]*>)",
                        rf'\1\n  <base href="{esc_attr(dir_base)}" />',
                        txt,
                        count=1,
                        flags=re.IGNORECASE,
                    )
                    body = txt
            return status, ctype, body, hdrs

        if target == pub:
            return 403, "text/html; charset=utf-8", "<h1>403 Forbidden</h1><p>Directory listing of root public_html projects is disabled. Please assign a specific project folder to your domain.</p>", {}
        allow_indexes = ht_cfg.get("indexes", bool(cfg.get("directory_listing", False)))
        if allow_indexes:
            html_dir = _render_directory_index(target, clean_rel or "/", raw_request_path)
            return 200, "text/html; charset=utf-8", html_dir, {"Cache-Control": "no-cache"}
        return 403, "text/html; charset=utf-8", "<h1>403 Forbidden</h1><p>Directory listing is disabled for this folder.</p>", {}

    return _serve_file_object(target, method, query, form, req_headers, cfg, proj_dir=target.parent)


def _serve_file_object(
    target: Path,
    method: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
    cfg: dict[str, Any],
    proj_dir: Path | None = None,
) -> tuple[int, str, bytes | str, dict[str, str]]:
    from ws_compat.public_html_runtime import execute_polyglot_file, get_runtime_settings

    ext = target.suffix.lower()
    rt_cfg = get_runtime_settings()
    if ext == ".php" and cfg.get("execute_php", True) and rt_cfg.get("polyglot_enabled", True) and rt_cfg.get("enabled_languages", {}).get("php", True):
        return _execute_php_file(target, method, query, form, req_headers)

    poly_res = execute_polyglot_file(
        target,
        proj_dir or target.parent,
        method,
        "/" + target.name,
        query,
        form,
        req_headers,
    )
    if poly_res is not None:
        return poly_res

    ctype = _guess_mime(target)
    cache_hdr = "no-cache" if ext in (".html", ".htm", ".php") else "public, max-age=86400, stale-while-revalidate=604800"
    return 200, ctype, target.read_bytes(), {"Cache-Control": cache_hdr}


# ---------------------------------------------------------------------------
# Admin UI Controller (`handle_public_html_admin`)
# ---------------------------------------------------------------------------

def _admin_dir_url(rel_dir: str, extra: str = "") -> str:
    base = "/ws-admin/public-html"
    params = []
    if rel_dir:
        params.append(f"dir={quote(rel_dir)}")
    if extra:
        params.append(extra)
    return f"{base}?{'&'.join(params)}" if params else base


def public_html_subnav_tabs(active_key: str, cur_dir: str = "") -> str:
    """Shared navigation tabs across all Public html sidebar sub-category pages."""
    files_href = _admin_dir_url(cur_dir) if cur_dir else "/ws-admin/public-html"
    items = [
        ("files", "File Manager", files_href, "folder"),
        ("runtime", "Backend & Runtimes", "/ws-admin/public-html?tab=runtime", "terminal"),
        ("pub-dbs", "Project Databases", "/ws-admin/database?tab=projects&ctx=public-html", "database"),
        ("settings", "cPanel & Domains", "/ws-admin/public-html?tab=settings", "sliders"),
    ]
    links = "".join(
        f'<a href="{esc_url(href)}" class="ws-tab{" is-active" if key == active_key else ""}">'
        f'{ui_icon(icon_name, 14)} {esc_html(label)}</a>'
        for key, label, href, icon_name in items
    )
    return f'<div class="ws-tabs" style="margin-bottom:20px;">{links}</div>'


def _render_file_editor_view(
    user: dict[str, Any],
    rel_file: str,
    rel_dir: str,
    notice: str,
    error: str,
) -> str:
    ok, content_text, err_or_clean = read_file_content(rel_file)
    if not ok:
        return render_admin_shell(
            "Public html Editor",
            "public-html",
            f'<div class="ws-card"><p>{esc_html(err_or_clean)}</p><p><a href="{esc_url(_admin_dir_url(rel_dir))}" class="ws-btn">← Back to Folder</a></p></div>',
            user,
            notice,
            error or err_or_clean,
            active_submenu="files",
        )

    cfg = get_public_html_settings()
    live_url = get_project_live_url(rel_file, is_dir=False, cfg=cfg)
    line_count = content_text.count("\n") + 1
    byte_size = len(content_text.encode("utf-8"))

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">{ui_icon('code', 22, '#0284c7')} Code Editor — <span class="mono" style="font-size:19px;">public_html/{esc_html(rel_file)}</span></h1>
        <p class="ws-muted tabular-nums" style="margin:4px 0 0;">{line_count} lines · {_format_size(byte_size)} · UTF-8 encoding</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <a href="{esc_url(live_url)}" target="_blank" class="ws-btn ws-btn-dark">{ui_icon('external', 14)} Preview Live</a>
        <a href="{esc_url(_admin_dir_url(rel_dir))}" class="ws-btn">{ui_icon('up', 14)} Back to File Manager</a>
      </div>
    </div>

    {public_html_subnav_tabs("files", rel_dir)}

    <div class="ws-card" style="padding:18px 20px;">
      <form id="ws_editor_form" method="post" action="{esc_url(_admin_dir_url(rel_dir, f'edit={quote(rel_file)}'))}">
        <input type="hidden" name="action" value="save_file" />
        <input type="hidden" name="target_file" value="{esc_attr(rel_file)}" />
        <input type="hidden" name="current_dir" value="{esc_attr(rel_dir)}" />
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;padding:8px 12px;background:#f8fafc;border:1px solid var(--ws-border);border-radius:7px;">
          <div style="display:flex;align-items:center;gap:8px;">
            {file_type_icon(Path(rel_file).name, is_dir=False, is_zip=False, size=18)}
            <code class="mono" style="font-size:12.5px;font-weight:700;">{esc_html(Path(rel_file).name)}</code>
          </div>
          <span class="ws-muted" style="font-size:12px;">Shortcuts: <code class="mono">Tab</code> indent · <code class="mono">Ctrl+S</code> save</span>
        </div>
        <div class="ws-field">
          <textarea
            id="ws_code_editor"
            name="file_content"
            class="ws-textarea mono"
            rows="24"
            spellcheck="false"
            style="font-size:13px;line-height:1.55;background:#0f172a;color:#e2e8f0;border-color:#1e293b;padding:16px;tab-size:2;"
          >{esc_html(content_text)}</textarea>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;justify-content:space-between;">
          <div style="display:flex;gap:10px;flex-wrap:wrap;">
            <button type="submit" name="after_save" value="stay" class="ws-btn ws-btn-primary">{ui_icon('check', 14)} Save Changes</button>
            <button type="submit" name="after_save" value="close" class="ws-btn ws-btn-dark">Save &amp; Close</button>
            <a href="{esc_url(_admin_dir_url(rel_dir))}" class="ws-btn">Cancel</a>
          </div>
          <span class="ws-muted tabular-nums" style="font-size:12px;">public_html/{esc_html(rel_file)}</span>
        </div>
      </form>
    </div>

    <script>
      (function() {{
        var ed = document.getElementById('ws_code_editor');
        var frm = document.getElementById('ws_editor_form');
        if (!ed) return;
        ed.addEventListener('keydown', function(e) {{
          if (e.key === 'Tab') {{
            e.preventDefault();
            var start = this.selectionStart;
            var end = this.selectionEnd;
            this.value = this.value.substring(0, start) + '  ' + this.value.substring(end);
            this.selectionStart = this.selectionEnd = start + 2;
          }} else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {{
            e.preventDefault();
            if (frm) frm.submit();
          }}
        }});
      }})();
    </script>
    """
    return render_admin_shell(f"Edit {Path(rel_file).name}", "public-html", body, user, notice, error, active_submenu="files")


def _render_settings_view(
    user: dict[str, Any],
    notice: str,
    error: str,
    preselect_project: str = "",
    reach_report: dict[str, Any] | None = None,
) -> str:
    cfg = get_public_html_settings()
    site_url = str(get_option("siteurl", "http://localhost:3000")).rstrip("/")
    parsed_site = urlparse(site_url)
    default_base_domain = (parsed_site.hostname or "example.com").lower()
    if default_base_domain in ("127.0.0.1", "0.0.0.0"):
        default_base_domain = "localhost"

    folders = list_all_folders()
    ok_pre, pre_clean = _clean_rel_path(preselect_project)
    selected_bind_proj = pre_clean if (ok_pre and pre_clean in folders) else (folders[0] if folders else "")

    folder_opts = '<option value="">(Root: public_html/)</option>' + "".join(
        f'<option value="{esc_attr(f)}" {"selected" if cfg.get("default_project") == f else ""}>public_html/{esc_html(f)}</option>'
        for f in folders
    )
    bind_folder_opts = (
        "".join(
            f'<option value="{esc_attr(f)}" {"selected" if selected_bind_proj == f else ""}>public_html/{esc_html(f)}</option>'
            for f in folders
        )
        if folders
        else '<option value="">No project folders found</option>'
    )

    mode = cfg.get("serving_mode", "hybrid")
    mount_prefix = cfg.get("mount_prefix", "/public_html")
    bindings = get_domain_bindings()
    active_bindings = sum(1 for b in bindings if b.get("enabled"))

    binding_rows = ""
    for b in bindings:
        proj_lbl = f"public_html/{b['project']}" if b["project"] else "public_html/"
        doc_lbl = f"/{b['doc_root']}" if b.get("doc_root") else ""
        reg_lbl = DOMAIN_REGISTRARS.get(b.get("registrar", "custom"), DOMAIN_REGISTRARS["custom"])["label"]
        guide = generate_dns_setup_guide(b["host"], b.get("registrar", "custom"), b.get("verify_token", ""))
        dns_rows_html = "".join(
            f'<tr><td class="mono">{esc_html(dr["type"])}</td><td class="mono">{esc_html(dr["host"])}</td><td class="mono" style="word-break:break-all;">{esc_html(dr["value"])}</td><td class="mono">{esc_html(dr["ttl"])}</td></tr>'
            for dr in guide["records"]
        )
        per_folder_opts = '<option value="">(Root: public_html/)</option>' + "".join(
            f'<option value="{esc_attr(f)}" {"selected" if b["project"] == f else ""}>public_html/{esc_html(f)}</option>'
            for f in folders
        )
        kind_text = "Subdomain" if b["kind"] == "subdomain" else "External Domain"
        state_html = (
            f'<span class="ws-status-label ws-status-ok">{ui_icon("check", 12, "#15803d")} Active</span>'
            if b["enabled"]
            else f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} Paused</span>'
        )
        ext_href = f"/?ws_pub_host={quote(b['host'])}"
        preview_href = f"/public_html/{'/'.join(quote(p) for p in b['project'].split('/'))}/" if b["project"] else "/public_html/"
        toggle_lbl = "Pause Host" if b["enabled"] else "Enable Host"
        binding_rows += f"""
        <tr>
          <td>
            <div style="display:flex;align-items:center;gap:8px;">
              {registrar_icon(b.get("registrar", "custom"), 18)}
              <strong class="mono" style="font-size:13.5px;">{esc_html(b['host'])}</strong>
            </div>
            <div class="ws-muted" style="font-size:12px;margin-top:3px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <span>{esc_html(kind_text)} · {esc_html(reg_lbl)}</span>
              {state_html}
            </div>
          </td>
          <td>
            <form method="post" action="/ws-admin/public-html?tab=settings" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:0;">
              <input type="hidden" name="action" value="update_domain_root" />
              <input type="hidden" name="bind_host" value="{esc_attr(b['host'])}" />
              <select name="target_project" class="ws-select mono" style="width:auto;min-width:155px;padding:4px 8px;font-size:12px;">{per_folder_opts}</select>
              <input type="text" name="doc_root" value="{esc_attr(b.get('doc_root', ''))}" class="ws-input mono" style="width:90px;padding:4px 8px;font-size:12px;" placeholder="/ (root)" title="Document root subfolder (e.g. public, dist, build)" />
              <button type="submit" class="ws-btn ws-btn-sm">Update Root</button>
            </form>
            <div class="ws-muted mono" style="font-size:11.5px;margin-top:4px;">{esc_html(proj_lbl + doc_lbl)}</div>
          </td>
          <td>
            <div style="display:flex;gap:6px;align-items:center;margin-bottom:6px;">
              <a href="{esc_url(ext_href)}" target="_blank" class="ws-btn ws-btn-sm ws-btn-dark">Preview ↗</a>
              <a href="/ws-admin/public-html?tab=settings&verify_dns={esc_attr(b['host'])}" class="ws-btn ws-btn-sm">Verify DNS</a>
              <details class="ws-action-menu">
                <summary class="ws-btn ws-btn-sm" style="padding:5px 9px;">▾</summary>
                <div class="ws-action-dropdown">
                  <a href="{esc_url(preview_href)}" target="_blank" class="ws-action-item">{ui_icon('folder-open', 14, '#475569')} Open Folder URL ↗</a>
                  <form method="post" action="/ws-admin/public-html?tab=settings" style="margin:0;">
                    <input type="hidden" name="action" value="toggle_domain_binding" />
                    <input type="hidden" name="bind_host" value="{esc_attr(b['host'])}" />
                    <button type="submit" class="ws-action-item">{ui_icon('pause' if b['enabled'] else 'play', 14, '#b45309' if b['enabled'] else '#15803d')} {toggle_lbl}</button>
                  </form>
                  <form method="post" action="/ws-admin/public-html?tab=settings" style="margin:0;">
                    <input type="hidden" name="action" value="delete_domain_binding" />
                    <input type="hidden" name="bind_host" value="{esc_attr(b['host'])}" />
                    <button type="submit" class="ws-action-item is-danger">{ui_icon('trash', 14, '#dc2626')} Remove Binding</button>
                  </form>
                </div>
              </details>
            </div>
            <details style="font-size:12px;">
              <summary style="cursor:pointer;color:#0369a1;font-weight:600;">DNS Instructions ({esc_html(reg_lbl)})</summary>
              <div style="margin-top:8px;padding:10px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;">
                <p class="ws-muted" style="margin:0 0 8px;font-size:12px;">{esc_html(guide['tip'])}</p>
                <table class="ws-table" style="font-size:11.5px;">
                  <thead><tr><th>Type</th><th>Host</th><th>Value</th><th>TTL</th></tr></thead>
                  <tbody>{dns_rows_html}</tbody>
                </table>
              </div>
            </details>
          </td>
        </tr>
        """

    if not binding_rows:
        binding_rows = '<tr><td colspan="3" class="ws-muted" style="text-align:center;padding:24px;">No subdomain or external domain assigned to any project yet. Use the form above to connect a domain from Cloudflare, Namecheap, GoDaddy, Hostinger, or any DNS registrar.</td></tr>'

    reg_opts = "".join(
        f'<option value="{esc_attr(rk)}">{esc_html(rv["label"])}</option>'
        for rk, rv in DOMAIN_REGISTRARS.items()
    )

    mode_label = {
        "hybrid": "Hybrid Mode",
        "primary_root": "Primary Web Root (/)",
        "project_root": "Project Mount",
    }.get(mode, mode)

    relay_st = get_frp_relay_status()
    srv_target = detect_server_target()
    reach = reach_report if reach_report is not None else check_public_ipv4_reachability(ports=(), refresh_egress=False)
    local_ip_display = str(reach.get("local_ip") or "127.0.0.1")
    local_ip_badge = (
        '<span class="ws-status-label ws-status-warn">Private / Link-Local (NAT)</span>'
        if reach.get("local_ip_is_private")
        else '<span class="ws-status-label ws-status-ok">Routable Public IPv4</span>'
    )
    egress_display = str(reach.get("egress_ip") or "Click Test Public IPv4 to probe")
    effective_dns_ip = str(srv_target.get("server_ip") or "")
    has_real_dns_ip = bool(effective_dns_ip and not effective_dns_ip.startswith("<"))
    dns_ip_html = (
        f'<strong class="mono" style="color:#15803d;">{esc_html(effective_dns_ip)}</strong>'
        if has_real_dns_ip
        else '<span class="ws-status-label ws-status-warn">Not Configured (Configure Relay or VPS Public IPv4)</span>'
    )
    relay_status = str(relay_st.get("status", "stopped"))
    if relay_status == "online":
        relay_badge = f'<span class="ws-status-label ws-status-ok">{ui_icon("check", 12, "#15803d")} Online (PID {int(relay_st.get("pid", 0))})</span>'
    elif relay_status == "starting":
        relay_badge = f'<span class="ws-status-label ws-status-warn">Connecting (PID {int(relay_st.get("pid", 0))})</span>'
    else:
        relay_badge = f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} Stopped</span>'

    frpc_badge = (
        '<span class="ws-status-label ws-status-ok">frpc Ready</span>'
        if relay_st.get("frpc_installed")
        else '<span class="ws-status-label ws-status-warn">frpc Not Installed</span>'
    )
    port_badges = ""
    if reach.get("ports"):
        port_badges = " ".join(
            f'<span class="ws-status-label {"ws-status-ok" if is_open else "ws-status-muted"}">Port {int(p)}: {"Open" if is_open else "Closed"}</span>'
            for p, is_open in reach["ports"].items()
        )
    else:
        port_badges = '<span class="ws-muted" style="font-size:12px;">Run "Test Public IPv4 &amp; Ports" to check inbound ports 80 / 443 / 3000.</span>'

    tok_placeholder = (
        "Token saved securely on server (leave blank to keep)"
        if relay_st.get("has_token")
        else "Paste WORKSHOP_FRP_TOKEN from your VPS"
    )

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">{ui_icon('globe', 22, '#0284c7')} cPanel, Domains &amp; Web Server Settings</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Connect external registrar domains or subdomains, assign document roots inside <code class="mono">public_html</code>, and configure web server behavior.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <a href="/" target="_blank" class="ws-btn ws-btn-dark">{ui_icon('external', 14)} Visit Main Domain</a>
        <a href="/ws-admin/public-html" class="ws-btn">{ui_icon('folder', 14)} File Manager</a>
      </div>
    </div>

    {public_html_subnav_tabs("settings")}

    <div class="ws-grid-3" style="margin-bottom:20px;">
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Active Domain Bindings</div>
          <div class="tabular-nums" style="font-size:22px;font-weight:800;margin-top:4px;">{len(bindings)} <span class="ws-muted" style="font-size:12.5px;font-weight:500;">({active_bindings} active)</span></div>
        </div>
        <div class="ws-icon-box" style="background:#eff6ff;color:#0284c7;">{ui_icon('globe', 20, '#0284c7')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Document Root Mode</div>
          <div style="font-size:15px;font-weight:700;margin-top:6px;color:#0f172a;">{esc_html(mode_label)}</div>
        </div>
        <div class="ws-icon-box" style="background:#f0fdf4;color:#15803d;">{ui_icon('server', 20, '#15803d')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Mount Prefix &amp; Folders</div>
          <div class="mono tabular-nums" style="font-size:14.5px;font-weight:700;margin-top:6px;">{esc_html(mount_prefix)} · {len(folders)} folders</div>
        </div>
        <div class="ws-icon-box" style="background:#fff7ed;color:#b45309;">{ui_icon('folder-open', 20, '#b45309')}</div>
      </div>
    </div>

    <!-- Public IPv4 Bridge & Reverse Proxy Relay (frp) -->
    <div class="ws-card" style="margin-bottom:22px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;padding-bottom:12px;border-bottom:1px solid var(--ws-border);">
        <div>
          <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('server', 16, '#0284c7')} Public IPv4 Bridge &amp; Reverse Proxy Relay (frp)</h3>
          <p class="ws-muted" style="margin:4px 0 0;font-size:12.5px;">Private/NAT IPs (like <code class="mono">169.254.x.x</code> or <code class="mono">192.168.x.x</code>) are blocked by DNS &amp; Cloudflare (Error 1002). Bridge this server onto a dedicated <strong>Public IPv4</strong> for standard <code class="mono">A</code> records worldwide.</p>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          {relay_badge}
          {frpc_badge}
        </div>
      </div>

      <div class="ws-grid-3" style="margin-bottom:14px;">
        <div style="padding:12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;">
          <div class="ws-muted" style="font-size:11.5px;font-weight:600;">Internal Server IP</div>
          <div class="mono" style="font-size:14px;font-weight:700;margin:4px 0;">{esc_html(local_ip_display)}</div>
          <div>{local_ip_badge}</div>
        </div>
        <div style="padding:12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;">
          <div class="ws-muted" style="font-size:11.5px;font-weight:600;">Active DNS A Record Public IPv4</div>
          <div style="font-size:14px;margin:4px 0;">{dns_ip_html}</div>
          <div class="ws-muted" style="font-size:11.5px;">Outbound NAT IP: <code class="mono">{esc_html(egress_display)}</code></div>
        </div>
        <div style="padding:12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;">
          <div class="ws-muted" style="font-size:11.5px;font-weight:600;">Inbound Port Reachability</div>
          <div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap;">{port_badges}</div>
        </div>
      </div>

      <form method="post" action="/ws-admin/public-html?tab=settings" style="margin-bottom:14px;">
        <input type="hidden" name="action" value="save_frp_relay" />
        <div class="ws-grid-3" style="margin-bottom:12px;">
          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="relay_ip">Relay Server Public IPv4</label>
            <input id="relay_ip" type="text" name="relay_ip" value="{esc_attr(str(relay_st.get('relay_ip', '')))}" class="ws-input mono" placeholder="e.g. 203.0.113.10 (VPS Public IPv4)" />
          </div>
          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="relay_port">Relay Control Port</label>
            <input id="relay_port" type="number" name="relay_port" value="{esc_attr(str(relay_st.get('relay_port', 7000)))}" min="1" max="65535" class="ws-input mono" />
          </div>
          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="relay_token">Relay Auth Token (Server-Only)</label>
            <input id="relay_token" type="password" name="relay_token" value="" autocomplete="new-password" class="ws-input mono" placeholder="{esc_attr(tok_placeholder)}" />
          </div>
        </div>
        <button type="submit" class="ws-btn ws-btn-primary">{ui_icon('check', 14)} Save Public IPv4 Relay Config</button>
      </form>

      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px;">
        <form method="post" action="/ws-admin/public-html?tab=settings" style="margin:0;">
          <input type="hidden" name="action" value="test_public_ipv4" />
          <button type="submit" class="ws-btn ws-btn-dark">{ui_icon('activity', 14)} Test Public IPv4 &amp; Ports</button>
        </form>
        <form method="post" action="/ws-admin/public-html?tab=settings" style="margin:0;">
          <input type="hidden" name="action" value="install_frp_binary" />
          <button type="submit" class="ws-btn">{ui_icon('download', 14)} Install frpc Client</button>
        </form>
        <form method="post" action="/ws-admin/public-html?tab=settings" style="margin:0;">
          <input type="hidden" name="action" value="start_frp_relay" />
          <button type="submit" class="ws-btn ws-btn-primary">{ui_icon('play', 14)} Start Public IPv4 Relay</button>
        </form>
        <form method="post" action="/ws-admin/public-html?tab=settings" style="margin:0;">
          <input type="hidden" name="action" value="stop_frp_relay" />
          <button type="submit" class="ws-btn">{ui_icon('pause', 14)} Stop Relay</button>
        </form>
      </div>

      <details style="font-size:12.5px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;padding:10px 12px;">
        <summary style="cursor:pointer;font-weight:600;color:#0369a1;">How to Host Your Own Public IPv4 Relay Node (1-Command VPS Setup)</summary>
        <p class="ws-muted" style="margin:8px 0 6px;">Run this on any Linux VPS (Ubuntu / Debian / CentOS) that already has a Public IPv4 and open ports <code class="mono">80</code>, <code class="mono">443</code>, and <code class="mono">7000</code>. It prints your Relay Public IPv4 and Auth Token to paste above:</p>
        <pre class="mono" style="margin:0;padding:8px 10px;background:#0f172a;color:#e2e8f0;border-radius:5px;overflow-x:auto;font-size:12px;">sudo bash Tunnel/frps-relay-setup.sh</pre>
      </details>
    </div>

    <!-- Per-Project Subdomain & External Domain Assignment -->
    <div class="ws-card" style="margin-bottom:22px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:16px;padding-bottom:12px;border-bottom:1px solid var(--ws-border);">
        <h3 class="ws-card-title" style="margin:0;border:none;padding:0;">{ui_icon('globe', 16, '#0284c7')} External Domain Company Setup, Subdomains &amp; Document Root</h3>
        <div class="ws-segmented" role="tablist" aria-label="Binding mode">
          <button type="button" id="ws_seg_sub" class="ws-seg-btn is-active" onclick="wsSetBindType('subdomain', this)">Subdomain</button>
          <button type="button" id="ws_seg_dom" class="ws-seg-btn" onclick="wsSetBindType('domain', this)">External / Custom Domain</button>
        </div>
      </div>
      <form method="post" action="/ws-admin/public-html?tab=settings" style="margin-bottom:20px;">
        <input type="hidden" name="action" value="add_domain_binding" />
        <input type="hidden" id="bind_type" name="bind_type" value="subdomain" />
        <div class="ws-grid-3" style="margin-bottom:14px;">
          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="bind_project">Target Project Folder (public_html)</label>
            <select id="bind_project" name="bind_project" class="ws-select mono">
              {bind_folder_opts}
            </select>
          </div>
          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="bind_registrar">Domain Company / DNS Provider</label>
            <select id="bind_registrar" name="registrar" class="ws-select">
              {reg_opts}
            </select>
          </div>
          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="bind_doc_root">Document Root Subfolder (optional)</label>
            <input id="bind_doc_root" type="text" name="doc_root" class="ws-input mono" placeholder="blank = root, or public, dist, build" />
          </div>
        </div>

        <div id="ws_bind_subdomain_box" class="ws-grid-2" style="margin-bottom:14px;">
          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="subdomain_prefix">Subdomain Name</label>
            <input id="subdomain_prefix" type="text" name="subdomain_prefix" class="ws-input mono" placeholder="app, shop, calc, portal" oninput="wsUpdateHostPreview()" />
          </div>
          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="base_domain">Parent Domain</label>
            <input id="base_domain" type="text" name="base_domain" value="{esc_attr(default_base_domain)}" class="ws-input mono" placeholder="yourdomain.com" oninput="wsUpdateHostPreview()" />
          </div>
        </div>

        <div id="ws_bind_domain_box" style="display:none;margin-bottom:14px;">
          <div class="ws-grid-2" style="align-items:end;">
            <div class="ws-field" style="margin-bottom:0;">
              <label class="ws-label" for="custom_domain">External Domain Name</label>
              <input id="custom_domain" type="text" name="custom_domain" class="ws-input mono" placeholder="mysoftware.com" oninput="wsUpdateHostPreview()" />
            </div>
            <label style="display:flex;align-items:center;gap:8px;padding-bottom:9px;font-size:13.5px;cursor:pointer;">
              <input type="checkbox" name="include_www" value="1" checked /> Also map <code class="mono">www.</code> alias automatically
            </label>
          </div>
        </div>

        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;padding-top:6px;">
          <div class="ws-muted" style="font-size:13px;">Live Host Preview: <code id="ws_host_preview" class="mono" style="background:#f1f5f9;padding:4px 9px;border-radius:5px;color:#0f172a;font-weight:600;">subdomain.{esc_html(default_base_domain)}</code></div>
          <button type="submit" class="ws-btn ws-btn-primary">{ui_icon('plus', 14)} Connect Subdomain / External Domain</button>
        </div>
      </form>

      <div class="ws-table-wrap" style="overflow:visible;">
        <table class="ws-table">
          <thead>
            <tr>
              <th>Assigned Hostname &amp; Registrar</th>
              <th>Project Folder &amp; Document Root (Changeable)</th>
              <th>DNS Guide &amp; Controls</th>
            </tr>
          </thead>
          <tbody>{binding_rows}</tbody>
        </table>
      </div>
    </div>

    <form method="post" action="/ws-admin/public-html?tab=settings">
      <input type="hidden" name="action" value="save_settings" />
      <div class="ws-grid-2" style="margin-bottom:20px;">
        <div class="ws-card">
          <h3 class="ws-card-title">{ui_icon('link', 16, '#0284c7')} Main Domain &amp; Document Root Routing</h3>

          <div class="ws-field">
            <label class="ws-label" for="serving_mode">Document Root Mode</label>
            <select id="serving_mode" name="serving_mode" class="ws-select">
              <option value="hybrid" {"selected" if mode == "hybrid" else ""}>Hybrid (Workshop on / + public_html on Mount URL &amp; Clean Root)</option>
              <option value="primary_root" {"selected" if mode == "primary_root" else ""}>Primary Web Root (cPanel Mode: Serve public_html directly on /)</option>
              <option value="project_root" {"selected" if mode == "project_root" else ""}>Selected Project Mount (Bind a chosen subfolder to Mount URL or /)</option>
            </select>
            <p class="ws-muted" style="margin:6px 0 0;">Note: <code class="mono">/ws-admin</code>, <code class="mono">/ws-login</code>, <code class="mono">/ws-json</code>, and <code class="mono">/apps</code> always remain accessible.</p>
          </div>

          <div class="ws-field">
            <label class="ws-label" for="mount_prefix">Mount URL Path Prefix</label>
            <input id="mount_prefix" type="text" name="mount_prefix" value="{esc_attr(mount_prefix)}" class="ws-input mono" placeholder="/public_html" />
            <p class="ws-muted" style="margin:6px 0 0;">Examples: <code class="mono">/public_html</code>, <code class="mono">/site</code>, <code class="mono">/web</code>, or <code class="mono">/</code> (with Selected Project Mount).</p>
          </div>

          <div class="ws-field">
            <label class="ws-label" for="default_project">Selected Default Project Folder (for Project Mount)</label>
            <select id="default_project" name="default_project" class="ws-select mono">
              {folder_opts}
            </select>
          </div>

          <div class="ws-field">
            <label class="ws-label" for="siteurl">Main Domain / Site URL</label>
            <input id="siteurl" type="url" name="siteurl" value="{esc_attr(site_url)}" class="ws-input mono" placeholder="https://yourdomain.com" />
          </div>

          <div class="ws-field">
            <label class="ws-label" for="cloudflare_tunnel_target">Cloudflare Tunnel Target CNAME (for Container / NAT / Local Wi-Fi)</label>
            <input id="cloudflare_tunnel_target" type="text" name="cloudflare_tunnel_target" value="{esc_attr(str(get_option('ws_cloudflare_tunnel_target', '') or ''))}" class="ws-input mono" placeholder="e.g. xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx.cfargotunnel.com" />
          </div>

          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="public_server_ip">Public VPS IPv4 Override (optional, for dedicated servers only)</label>
            <input id="public_server_ip" type="text" name="public_server_ip" value="{esc_attr(str(get_option('ws_public_server_ip', '') or ''))}" class="ws-input mono" placeholder="Leave blank in container/tunnel mode (never use 169.254.x.x)" />
          </div>
        </div>

        <div class="ws-card">
          <h3 class="ws-card-title">{ui_icon('sliders', 16, '#0284c7')} Web Server Behavior (Apache / cPanel Directives)</h3>

          <div class="ws-field">
            <label class="ws-label" for="index_files">Directory Index Priority</label>
            <input id="index_files" type="text" name="index_files" value="{esc_attr(str(cfg.get('index_files', 'index.html, index.htm, index.php, default.html')))}" class="ws-input mono" />
            <p class="ws-muted" style="margin:6px 0 0;">Comma-separated filenames checked when opening a folder URL.</p>
          </div>

          <div class="ws-field" style="display:flex;align-items:flex-start;gap:10px;">
            <input id="direct_root_access" type="checkbox" name="direct_root_access" value="1" {"checked" if cfg.get("direct_root_access") else ""} style="margin-top:3px;" />
            <div>
              <label for="direct_root_access" style="font-weight:600;cursor:pointer;">Direct Clean Root Fallback (Hybrid Mode)</label>
              <div class="ws-muted">Automatically serve <code class="mono">/project-name/</code> from <code class="mono">public_html/project-name/</code> when no CMS page uses that slug.</div>
            </div>
          </div>

          <div class="ws-field" style="display:flex;align-items:flex-start;gap:10px;">
            <input id="directory_listing" type="checkbox" name="directory_listing" value="1" {"checked" if cfg.get("directory_listing") else ""} style="margin-top:3px;" />
            <div>
              <label for="directory_listing" style="font-weight:600;cursor:pointer;">Enable Directory Browsing (Options +Indexes)</label>
              <div class="ws-muted">Show a clean file index page if a folder does not contain an <code class="mono">index.html</code> or <code class="mono">index.php</code>.</div>
            </div>
          </div>

          <div class="ws-field" style="display:flex;align-items:flex-start;gap:10px;">
            <input id="spa_fallback" type="checkbox" name="spa_fallback" value="1" {"checked" if cfg.get("spa_fallback") else ""} style="margin-top:3px;" />
            <div>
              <label for="spa_fallback" style="font-weight:600;cursor:pointer;">SPA Client-Side Routing Fallback (React / Vue / Vite)</label>
              <div class="ws-muted">Route unmatched extensionless subpaths to <code class="mono">index.html</code> inside the active web root.</div>
            </div>
          </div>

          <div class="ws-field" style="display:flex;align-items:flex-start;gap:10px;">
            <input id="execute_php" type="checkbox" name="execute_php" value="1" {"checked" if cfg.get("execute_php") else ""} style="margin-top:3px;" />
            <div>
              <label for="execute_php" style="font-weight:600;cursor:pointer;">Execute PHP Scripts inside public_html</label>
              <div class="ws-muted">Runs <code class="mono">.php</code> files with PHP CLI/CGI when installed on the server.</div>
            </div>
          </div>

          <div class="ws-field" style="display:flex;align-items:flex-start;gap:10px;">
            <input id="auto_extract_zip" type="checkbox" name="auto_extract_zip" value="1" {"checked" if cfg.get("auto_extract_zip") else ""} style="margin-top:3px;" />
            <div>
              <label for="auto_extract_zip" style="font-weight:600;cursor:pointer;">Auto-Extract Uploaded ZIP Bundles by Default</label>
            </div>
          </div>

          <div class="ws-field" style="display:flex;align-items:flex-start;gap:10px;margin-bottom:0;">
            <input id="show_on_homepage" type="checkbox" name="show_on_homepage" value="1" {"checked" if cfg.get("show_on_homepage") else ""} style="margin-top:3px;" />
            <div>
              <label for="show_on_homepage" style="font-weight:600;cursor:pointer;">Show Hosted Projects Showcase on CMS Homepage</label>
            </div>
          </div>
        </div>
      </div>

      <button type="submit" class="ws-btn ws-btn-primary">{ui_icon('check', 14)} Save cPanel &amp; Routing Settings</button>
    </form>

    <script>
      function wsSetBindType(kind, btn) {{
        var hidden = document.getElementById('bind_type');
        if (hidden) hidden.value = kind;
        document.querySelectorAll('#ws_seg_sub, #ws_seg_dom').forEach(function(b) {{
          b.classList.toggle('is-active', b === btn);
        }});
        document.getElementById('ws_bind_subdomain_box').style.display = (kind === 'subdomain') ? 'grid' : 'none';
        document.getElementById('ws_bind_domain_box').style.display = (kind === 'domain') ? 'block' : 'none';
        wsUpdateHostPreview();
      }}
      function wsUpdateHostPreview() {{
        var kind = document.getElementById('bind_type').value;
        var out = document.getElementById('ws_host_preview');
        if (kind === 'subdomain') {{
          var s = (document.getElementById('subdomain_prefix').value || 'subdomain').trim().toLowerCase();
          var b = (document.getElementById('base_domain').value || 'yourdomain.com').trim().toLowerCase();
          out.textContent = s + '.' + b;
        }} else {{
          var d = (document.getElementById('custom_domain').value || 'mysoftware.com').trim().toLowerCase();
          out.textContent = d;
        }}
      }}
    </script>
    """
    return render_admin_shell("Public html Settings", "public-html", body, user, notice, error, active_submenu="settings")


def _render_runtime_view(
    user: dict[str, Any],
    notice: str,
    error: str,
    selected_project: str = "",
    task_output: str = "",
) -> str:
    from ws_compat.public_html_runtime import (
        detect_available_runtimes,
        detect_project_stack,
        get_project_config,
        get_runtime_settings,
        list_managed_services,
        read_project_env_text,
        read_project_service_log,
    )
    from ws_includes.project_db import list_project_databases

    rt_cfg = get_runtime_settings()
    enabled = rt_cfg.get("enabled_languages", {})
    runtimes = detect_available_runtimes()
    folders = list_all_folders()
    services = list_managed_services()

    ok_sel, clean_sel = _clean_rel_path(selected_project)
    active_proj = clean_sel if (ok_sel and clean_sel in folders) else (folders[0] if folders else "")

    runtime_rows = ""
    for r in runtimes:
        avail_badge = (
            f'<span class="ws-status-label ws-status-ok">{ui_icon("check", 12, "#15803d")} Active</span>'
            if r["available"]
            else f'<span class="ws-status-label ws-status-warn">{ui_icon("pause", 12, "#b45309")} Binary Missing</span>'
        )
        runtime_rows += f"""
        <tr>
          <td>
            <div style="display:flex;align-items:center;gap:8px;">
              {tech_icon(r['key'], 22)}
              <strong>{esc_html(r['label'])}</strong>
            </div>
          </td>
          <td>{avail_badge}</td>
          <td class="mono" style="font-size:12px;">{esc_html(r['version'])}</td>
          <td class="mono" style="font-size:12px;color:#475569;">{esc_html(r['path'] or 'auto-detect')}</td>
          <td style="font-size:12.5px;">{esc_html(r['mode'])}</td>
        </tr>
        """

    lang_labels = [
        ("python", "Python (WSGI / handle_request / CGI .py)"),
        ("nodejs", "Node.js & npm (Express / Vite / React / Server JS)"),
        ("typescript_bun", "TypeScript & Bun (.ts / .tsx)"),
        ("php", "PHP / CGI (.php)"),
        ("laravel", "Laravel / Blade MVC Bridge"),
        ("c_cpp", "C & C++ Compiler (gcc / g++)"),
        ("perl", "Perl CGI (.pl)"),
        ("bash", "Bash / Shell Scripts (.sh)"),
        ("ruby", "Ruby (.rb)"),
        ("go", "Go (golang .go)"),
        ("rust", "Rust (rustc)"),
        ("java", "Java (JDK)"),
        ("proxy_apps", "Managed Background Proxy App Servers (3101–3999)"),
    ]
    lang_checks = "".join(
        f'<label style="display:flex;align-items:center;gap:8px;font-size:13px;cursor:pointer;">'
        f'<input type="checkbox" name="lang_{esc_attr(k)}" value="1" {"checked" if enabled.get(k) else ""} />'
        f'<span>{esc_html(lbl)}</span></label>'
        for k, lbl in lang_labels
    )

    proj_opts = "".join(
        f'<option value="{esc_attr(f)}" {"selected" if active_proj == f else ""}>public_html/{esc_html(f)}</option>'
        for f in folders
    )

    proj_panel = ""
    if active_proj:
        proj_dir = (get_public_html_dir() / active_proj).resolve()
        det = detect_project_stack(proj_dir)
        pcfg = get_project_config(active_proj)
        env_txt = read_project_env_text(active_proj)
        svc_log = read_project_service_log(active_proj)
        is_running = any(s["project"] == active_proj and s["running"] for s in services)
        cur_stack = pcfg.get("stack", "auto")
        cur_port = pcfg.get("proxy_port") or "auto (3101+)"
        cur_cmd = pcfg.get("start_cmd") or det.get("suggested_start", "")
        proj_dbs = list_project_databases(project_key_filter=f"pub:{active_proj}")

        stack_opts = "".join(
            f'<option value="{esc_attr(sv)}" {"selected" if cur_stack == sv else ""}>{esc_html(sl)}</option>'
            for sv, sl in [
                ("auto", f"Auto-Detect ({det['stack'].upper()})"),
                ("static", "Static HTML / CSS / JS"),
                ("python", "Python Web App (WSGI / app.py / CGI)"),
                ("nodejs", "Node.js Backend / Express"),
                ("nodejs-spa", "React / Vite / Vue Built SPA (dist/)"),
                ("typescript_bun", "Bun / TypeScript"),
                ("laravel", "Laravel PHP MVC Bridge"),
                ("php", "PHP Application"),
                ("c_cpp", "C / C++ Compiled CGI"),
                ("proxy", "Managed Background Process Proxy"),
            ]
        )
        svc_badge = (
            f'<span class="ws-status-label ws-status-ok">{ui_icon("activity", 12, "#15803d")} Running (PID {pcfg["pid"]} · :{pcfg["proxy_port"]})</span>'
            if is_running
            else f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} On-Demand Ready</span>'
        )
        pdb_list_html = "".join(
            f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px 12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:7px;flex-wrap:wrap;">'
            f'<span class="mono" style="font-size:12.5px;"><strong>{esc_html(pdb["db_name"])}</strong> <span class="ws-muted">({esc_html(pdb["engine"].upper())}, {pdb["table_count"] if pdb["browsable"] else "External"} {"tables" if pdb["browsable"] else ""})</span></span>'
            f'<div style="display:flex;gap:6px;flex-wrap:wrap;">'
            + (
                f'<a href="/ws-admin/database?tab=projects&ctx=public-html&proj_db={quote(pdb["db_id"])}" class="ws-btn ws-btn-sm ws-btn-primary">Open Tables &amp; SQL ↗</a>'
                f'<a href="/ws-admin/database?tab=projects&export_proj_db={quote(pdb["db_id"])}" class="ws-btn ws-btn-sm">Export .SQL</a>'
                f'<form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="display:inline;margin:0;">'
                f'<input type="hidden" name="action" value="delete_project_db" />'
                f'<input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />'
                f'<input type="hidden" name="proj_db" value="{esc_attr(pdb["db_id"])}" />'
                f'<button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">Delete</button>'
                f'</form>'
                if pdb["browsable"]
                else ""
            )
            + '</div></div>'
            for pdb in proj_dbs
        ) or '<div class="ws-muted" style="padding:10px 12px;background:#f8fafc;border:1px dashed #cbd5e1;border-radius:7px;font-size:12.5px;">No database created for this project yet. Use the provisioner below.</div>'

        proj_panel = f"""
        <div class="ws-grid-4" style="margin-bottom:18px;">
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 16px;">
            <div>
              <div class="ws-muted" style="font-size:12px;font-weight:600;">Detected Stack</div>
              <div class="mono" style="font-size:15px;font-weight:700;margin-top:4px;">{esc_html(det['stack'].upper())}</div>
            </div>
            {tech_icon(det['stack'], 30)}
          </div>
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 16px;">
            <div>
              <div class="ws-muted" style="font-size:12px;font-weight:600;">Process Status</div>
              <div style="margin-top:6px;">{svc_badge}</div>
            </div>
            <div class="ws-icon-box" style="background:#f0fdf4;color:#15803d;">{ui_icon('activity', 18, '#15803d')}</div>
          </div>
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 16px;">
            <div>
              <div class="ws-muted" style="font-size:12px;font-weight:600;">Proxy Port</div>
              <div class="mono tabular-nums" style="font-size:15px;font-weight:700;margin-top:4px;">{esc_html(str(cur_port))}</div>
            </div>
            <div class="ws-icon-box" style="background:#eff6ff;color:#0284c7;">{ui_icon('server', 18, '#0284c7')}</div>
          </div>
          <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 16px;">
            <div>
              <div class="ws-muted" style="font-size:12px;font-weight:600;">Project Databases</div>
              <div class="tabular-nums" style="font-size:18px;font-weight:800;margin-top:4px;">{len(proj_dbs)}</div>
            </div>
            <div class="ws-icon-box" style="background:#fff7ed;color:#b45309;">{ui_icon('database', 18, '#b45309')}</div>
          </div>
        </div>

        <div class="ws-card" style="margin-bottom:20px;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;padding-bottom:14px;margin-bottom:16px;border-bottom:1px solid var(--ws-border);">
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
              {tech_icon(det['stack'], 26)}
              <form method="get" action="/ws-admin/public-html" style="display:flex;gap:8px;align-items:center;margin:0;">
                <input type="hidden" name="tab" value="runtime" />
                <select name="project" class="ws-select mono" style="min-width:220px;" onchange="this.form.submit()">{proj_opts}</select>
                <a href="/public_html/{quote(active_proj)}/" target="_blank" class="ws-btn ws-btn-dark ws-btn-sm">{ui_icon('external', 13)} Launch App</a>
                <a href="{esc_url(_admin_dir_url(active_proj))}" class="ws-btn ws-btn-sm">{ui_icon('folder-open', 13)} Browse Files</a>
              </form>
            </div>
            <div class="ws-segmented" role="tablist" aria-label="Runtime project workspace">
              <button type="button" id="ws_rt_tab_stack" class="ws-seg-btn is-active" onclick="wsRtSwitch('stack')">{ui_icon('terminal', 13)} Stack, Build &amp; Service</button>
              <button type="button" id="ws_rt_tab_env" class="ws-seg-btn" onclick="wsRtSwitch('env')">{ui_icon('code', 13)} .env &amp; Logs</button>
              <button type="button" id="ws_rt_tab_db" class="ws-seg-btn" onclick="wsRtSwitch('db')">{ui_icon('database', 13)} Databases ({len(proj_dbs)})</button>
            </div>
          </div>

          <div id="ws_rt_panel_stack">
            <div class="ws-grid-2" style="gap:20px;align-items:start;">
              <div>
                <h4 style="margin:0 0 12px;font-size:14px;">Stack Configuration</h4>
                <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}">
                  <input type="hidden" name="action" value="save_project_runtime" />
                  <input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />
                  <div class="ws-grid-2">
                    <div class="ws-field">
                      <label class="ws-label">Runtime / Stack Mode</label>
                      <select name="proj_stack" class="ws-select">{stack_opts}</select>
                    </div>
                    <div class="ws-field">
                      <label class="ws-label">Entry File (Optional)</label>
                      <input type="text" name="proj_entry" value="{esc_attr(pcfg.get('entry_file') or det.get('entry', ''))}" class="ws-input mono" placeholder="app.py, server.js, index.html" />
                    </div>
                  </div>
                  <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm">Save Project Runtime</button>
                </form>

                <div style="padding-top:14px;margin-top:16px;border-top:1px solid var(--ws-border);">
                  <div class="ws-label">Dependencies &amp; Build Tasks</div>
                  <div style="display:flex;gap:8px;flex-wrap:wrap;">
                    <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="margin:0;">
                      <input type="hidden" name="action" value="run_build_task" />
                      <input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />
                      <input type="hidden" name="task_kind" value="npm_install" />
                      <button type="submit" class="ws-btn ws-btn-sm">npm install</button>
                    </form>
                    <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="margin:0;">
                      <input type="hidden" name="action" value="run_build_task" />
                      <input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />
                      <input type="hidden" name="task_kind" value="npm_build" />
                      <button type="submit" class="ws-btn ws-btn-sm">npm run build</button>
                    </form>
                    <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="margin:0;">
                      <input type="hidden" name="action" value="run_build_task" />
                      <input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />
                      <input type="hidden" name="task_kind" value="bun_install" />
                      <button type="submit" class="ws-btn ws-btn-sm">bun install</button>
                    </form>
                    <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="margin:0;">
                      <input type="hidden" name="action" value="run_build_task" />
                      <input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />
                      <input type="hidden" name="task_kind" value="pip_install" />
                      <button type="submit" class="ws-btn ws-btn-sm">pip install requirements.txt</button>
                    </form>
                  </div>
                </div>
              </div>

              <div>
                <h4 style="margin:0 0 12px;font-size:14px;">Managed Background App Server</h4>
                <p class="ws-muted" style="margin:0 0 10px;font-size:12.5px;">Launch Express, Next.js, FastAPI, or Go servers on ports <code class="mono">3101–3999</code>.</p>
                <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="display:flex;gap:8px;flex-wrap:wrap;align-items:flex-end;">
                  <input type="hidden" name="action" value="start_project_service" />
                  <input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />
                  <div style="flex:1;min-width:190px;">
                    <label class="ws-label">Start Command</label>
                    <input type="text" name="start_cmd" value="{esc_attr(cur_cmd)}" class="ws-input mono" placeholder="node server.js or python3 app.py" />
                  </div>
                  <div style="width:95px;">
                    <label class="ws-label">Port</label>
                    <input type="number" name="proxy_port" value="{esc_attr(str(pcfg.get('proxy_port') or ''))}" class="ws-input mono" placeholder="Auto" min="3100" max="3999" />
                  </div>
                  <button type="submit" class="ws-btn ws-btn-primary">{ui_icon('play', 13)} {"Restart" if is_running else "Start"}</button>
                </form>
                {f'<form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="margin-top:10px;"><input type="hidden" name="action" value="stop_project_service" /><input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" /><button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">{ui_icon("stop", 12)} Stop Running Service (Port {esc_html(str(cur_port))})</button></form>' if is_running else ''}
              </div>
            </div>
          </div>

          <div id="ws_rt_panel_env" style="display:none;">
            <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="margin-bottom:16px;">
              <input type="hidden" name="action" value="save_project_env" />
              <input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />
              <div class="ws-field">
                <label class="ws-label">Project Environment Variables (<code class="mono">.env</code> — protected from public web access)</label>
                <textarea name="env_content" rows="8" class="ws-textarea mono" style="font-size:12.5px;background:#0f172a;color:#e2e8f0;padding:12px;" placeholder="APP_ENV=production&#10;API_KEY=your_secret&#10;WORKSHOP_API_BASE=/ws-json/app/v1">{esc_html(env_txt)}</textarea>
              </div>
              <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm">{ui_icon('check', 13)} Save .env File</button>
            </form>
            <div>
              <div class="ws-label">Service Runtime Log</div>
              <pre class="mono" style="background:#0f172a;color:#cbd5e1;padding:12px;border-radius:7px;font-size:12px;max-height:190px;overflow:auto;margin:0;">{esc_html(svc_log or 'No service logs recorded for this project yet.')}</pre>
            </div>
          </div>

          <div id="ws_rt_panel_db" style="display:none;">
            <div style="display:grid;gap:8px;margin-bottom:14px;">
              {pdb_list_html}
            </div>
            <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}" style="margin-bottom:14px;padding:12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;">
              <input type="hidden" name="action" value="provision_project_db" />
              <input type="hidden" name="runtime_project" value="{esc_attr(active_proj)}" />
              <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
                <select id="ws_pub_rt_db_eng" name="db_engine" class="ws-select" style="width:auto;min-width:160px;padding:6px 9px;font-size:12.5px;" onchange="wsTogglePubRtDb()">
                  <option value="sqlite">Local SQLite (app.db)</option>
                  <option value="mysql">External MySQL</option>
                  <option value="postgresql">External PostgreSQL</option>
                  <option value="mariadb">External MariaDB</option>
                </select>
                <input id="ws_pub_rt_db_file" type="text" name="db_filename" value="app.db" class="ws-input mono" style="width:140px;padding:6px 9px;font-size:12.5px;" placeholder="app.db" title="SQLite filename" />
                <input id="ws_pub_rt_tbl" type="text" name="initial_table" value="app_items" class="ws-input mono" style="width:140px;padding:6px 9px;font-size:12.5px;" placeholder="starter table" title="Optional starter table" />
                <button type="submit" class="ws-btn ws-btn-dark ws-btn-sm">{ui_icon('plus', 13)} Create &amp; Wire DB</button>
              </div>
              <div id="ws_pub_rt_db_ext" style="display:none;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin-top:10px;">
                <input type="text" name="ext_host" value="127.0.0.1" class="ws-input mono" style="padding:6px 9px;font-size:12.5px;" placeholder="Host" />
                <input type="text" name="ext_port" class="ws-input mono" style="padding:6px 9px;font-size:12.5px;" placeholder="Port" />
                <input type="text" name="ext_db_name" class="ws-input mono" style="padding:6px 9px;font-size:12.5px;" placeholder="Database Name" />
                <input type="text" name="ext_user" class="ws-input mono" style="padding:6px 9px;font-size:12.5px;" placeholder="Username" />
                <input type="password" name="ext_password" class="ws-input mono" style="padding:6px 9px;font-size:12.5px;" placeholder="Password" />
              </div>
            </form>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
              <a href="/ws-admin/database?tab=projects&ctx=public-html&target={quote('pub:' + active_proj)}" class="ws-btn ws-btn-sm">{ui_icon('database', 13)} Project DB Studio ↗</a>
              <a href="/ws-admin/baas-models" class="ws-btn ws-btn-sm">{ui_icon('layers', 13)} BaaS Data Models</a>
              <a href="/ws-admin/api-keys" class="ws-btn ws-btn-sm">{ui_icon('key', 13)} API Keys &amp; Webhooks</a>
              <a href="/ws-admin/cron" class="ws-btn ws-btn-sm">Cron Jobs</a>
              <a href="/ws-admin/security" class="ws-btn ws-btn-sm">WAF &amp; Security</a>
            </div>
          </div>

          {f'<div style="margin-top:16px;padding-top:14px;border-top:1px solid var(--ws-border);"><div class="ws-label">Latest Build / Task Output</div><pre class="mono" style="background:#0f172a;color:#cbd5e1;padding:12px;border-radius:7px;font-size:12px;max-height:170px;overflow:auto;margin:0;">{esc_html(task_output)}</pre></div>' if task_output else ''}
        </div>
        """
    else:
        proj_panel = '<div class="ws-card" style="margin-bottom:20px;"><p class="ws-muted" style="margin:0;">Create or upload a project folder in <a href="/ws-admin/public-html">File Manager</a> to configure per-project runtimes, <code class="mono">.env</code>, SQLite DB, builds, and background servers.</p></div>'

    pub_dbs_by_proj: dict[str, list[dict[str, Any]]] = {}
    for pdb in list_project_databases(scope_filter="public_html"):
        pkey = str(pdb.get("project_key") or "")
        if pkey.startswith("pub:"):
            pub_dbs_by_proj.setdefault(pkey[len("pub:"):], []).append(pdb)

    svc_rows = ""
    for s in services:
        if not s["start_cmd"] and not s["running"]:
            continue
        st_b = (
            f'<span class="ws-status-label ws-status-ok">{ui_icon("activity", 12, "#15803d")} Running (PID {s["pid"]})</span>'
            if s["running"]
            else f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} Stopped</span>'
        )
        sdbs = pub_dbs_by_proj.get(s["project"], [])
        first_sb = next((d for d in sdbs if d.get("browsable")), None)
        if first_sb:
            svc_db_btn = f'<a href="/ws-admin/database?tab=projects&ctx=public-html&proj_db={quote(first_sb["db_id"])}" class="ws-btn ws-btn-sm ws-btn-primary">{ui_icon("database", 12)} Database ({esc_html(first_sb["db_name"])})</a>'
        else:
            svc_db_btn = f'<a href="/ws-admin/database?tab=projects&ctx=public-html&target={quote("pub:" + s["project"])}" class="ws-btn ws-btn-sm">{ui_icon("database", 12)} + Create DB</a>'
        svc_rows += f"""
        <tr>
          <td class="mono"><strong>{esc_html(s['project'])}</strong></td>
          <td class="mono" style="font-size:12px;">{esc_html(s['start_cmd'])}</td>
          <td class="mono tabular-nums">{esc_html(str(s['port'] or '—'))}</td>
          <td>{st_b}</td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <a href="/ws-admin/public-html?tab=runtime&project={quote(s['project'])}" class="ws-btn ws-btn-sm">{ui_icon('sliders', 12)} Manage</a>
              {svc_db_btn}
            </div>
          </td>
        </tr>
        """

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">{ui_icon('terminal', 22, '#0284c7')} Public html — Polyglot App Runtime &amp; Backend Stack</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Control programming languages, compilers, packages, <code class="mono">.env</code> secrets, databases, and live backend services inside <code class="mono">public_html</code>.</p>
      </div>
      <div style="display:flex;gap:8px;">
        <a href="/ws-admin/public-html" class="ws-btn">{ui_icon('folder', 14)} File Manager</a>
      </div>
    </div>

    {public_html_subnav_tabs("runtime")}

    {proj_panel}

    <div class="ws-grid-2" style="margin-bottom:20px;align-items:start;">
      <div class="ws-card">
        <h3 class="ws-card-title">{ui_icon('sliders', 16, '#0284c7')} Global Polyglot Execution &amp; CORS Policy</h3>
        <form method="post" action="/ws-admin/public-html?tab=runtime&project={quote(active_proj)}">
          <input type="hidden" name="action" value="save_runtime_settings" />
          <div class="ws-field" style="display:flex;align-items:center;gap:10px;">
            <input id="polyglot_enabled" type="checkbox" name="polyglot_enabled" value="1" {"checked" if rt_cfg.get("polyglot_enabled") else ""} />
            <label for="polyglot_enabled" style="font-weight:700;cursor:pointer;">Enable Multi-Language App Execution inside public_html</label>
          </div>
          <div class="ws-grid-2" style="margin-bottom:14px;">
            <div class="ws-field" style="margin-bottom:0;">
              <label class="ws-label">Script Execution Timeout (Seconds)</label>
              <input type="number" name="execution_timeout" value="{esc_attr(str(rt_cfg.get('execution_timeout', 12)))}" min="2" max="60" class="ws-input mono" />
            </div>
            <div class="ws-field" style="margin-bottom:0;">
              <label class="ws-label">API CORS Allow-Origin</label>
              <input type="text" name="cors_allow_origin" value="{esc_attr(str(rt_cfg.get('cors_allow_origin', '*')))}" class="ws-input mono" placeholder="*" />
            </div>
          </div>
          <div class="ws-field" style="display:flex;align-items:center;gap:10px;">
            <input id="enable_api_cors" type="checkbox" name="enable_api_cors" value="1" {"checked" if rt_cfg.get("enable_api_cors") else ""} />
            <label for="enable_api_cors" style="font-weight:600;cursor:pointer;">Send CORS Headers for Backend API Endpoints</label>
          </div>
          <div class="ws-label" style="margin-bottom:8px;">Enabled Languages &amp; Runtimes</div>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px;margin-bottom:16px;">
            {lang_checks}
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">{ui_icon('check', 14)} Save Runtime Policy</button>
        </form>
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">{ui_icon('server', 16, '#0284c7')} System Languages, Compilers &amp; Backend Engines</h3>
        <div class="ws-table-wrap">
          <table class="ws-table">
            <thead><tr><th>Technology</th><th>Status</th><th>Version</th><th>Path</th><th>Mode</th></tr></thead>
            <tbody>{runtime_rows}</tbody>
          </table>
        </div>
      </div>
    </div>

    {f'<div class="ws-card"><h3 class="ws-card-title">{ui_icon("activity", 16, "#0284c7")} Managed Background Services</h3><div class="ws-table-wrap"><table class="ws-table"><thead><tr><th>Project</th><th>Command</th><th>Port</th><th>Status</th><th>Action</th></tr></thead><tbody>{svc_rows}</tbody></table></div></div>' if svc_rows else ''}

    <script>
      function wsRtSwitch(key) {{
        ['stack', 'env', 'db'].forEach(function(k) {{
          var p = document.getElementById('ws_rt_panel_' + k);
          var b = document.getElementById('ws_rt_tab_' + k);
          if (p) p.style.display = (k === key) ? 'block' : 'none';
          if (b) b.classList.toggle('is-active', k === key);
        }});
      }}
      function wsTogglePubRtDb() {{
        var el = document.getElementById('ws_pub_rt_db_eng');
        if (!el) return;
        var v = el.value;
        var isSql = (v === 'sqlite');
        document.getElementById('ws_pub_rt_db_file').style.display = isSql ? 'inline-block' : 'none';
        document.getElementById('ws_pub_rt_tbl').style.display = isSql ? 'inline-block' : 'none';
        document.getElementById('ws_pub_rt_db_ext').style.display = isSql ? 'none' : 'grid';
      }}
    </script>
    """
    return render_admin_shell("Public html Backend & Runtimes", "public-html", body, user, notice, error, active_submenu="runtime")


def handle_public_html_admin(
    method: str,
    user: dict[str, Any],
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, Any],
) -> tuple[int, str, bytes | str, dict[str, str]]:
    ensure_demo_public_html_project()
    notice = str(query.get("notice", ""))
    error = str(query.get("error", ""))

    # 1. Raw File Download
    if query.get("download"):
        ok_dl, dl_path, _ = _resolve_pub_path(query["download"])
        if ok_dl and dl_path.is_file():
            safe_dl_name = dl_path.name.replace('"', "").replace("\r", "").replace("\n", "")
            return (
                200,
                _guess_mime(dl_path),
                dl_path.read_bytes(),
                {"Content-Disposition": f'attachment; filename="{safe_dl_name}"'},
            )
        error = "Requested file for download was not found."

    # 1b. Passive DNS Check on Settings Tab
    if query.get("verify_dns"):
        dns_res = check_domain_dns_status(query["verify_dns"])
        if dns_res["ok"]:
            notice = dns_res["message"]
        else:
            error = dns_res["message"]

    cur_dir_raw = str(form.get("current_dir") or query.get("dir") or "")
    ok_cur, _, cur_dir = _resolve_pub_path(cur_dir_raw)
    if not ok_cur:
        cur_dir = ""
        error = error or "Invalid folder requested; returned to public_html root."

    # 2. POST Mutations
    if method == "POST":
        action = str(form.get("action", "")).strip()
        if action == "upload_project":
            auto_ex = bool(form.get("auto_extract"))
            ok, msg = upload_files_to_dir(cur_dir, files, "project_file", auto_extract_zip=auto_ex)
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "create_project_in_folder":
            has_db_fields = ("project_auto_db" in form) or ("project_db_engine" in form)
            req_eng = str(form.get("project_db_engine", "sqlite"))
            use_auto_db = (bool(form.get("project_auto_db")) and req_eng != "none") if has_db_fields else True
            ok, msg = create_project_in_folder(
                cur_dir,
                str(form.get("project_folder", "")),
                stack=str(form.get("project_stack", "html5")),
                domain_raw=str(form.get("project_domain", "")),
                bind_type=str(form.get("project_bind_type", "domain")),
                registrar=str(form.get("project_registrar", "custom")),
                doc_root=str(form.get("project_doc_root", "")),
                auto_start=bool(form.get("auto_start")),
                set_primary_root=bool(form.get("set_primary_root")),
                auto_db=use_auto_db,
                db_engine=req_eng,
                db_filename=str(form.get("project_db_filename", "app.db")),
                initial_table=str(form.get("project_db_table", "app_items")),
                ext_host=str(form.get("ext_host", "127.0.0.1")),
                ext_port=str(form.get("ext_port", "")),
                ext_db_name=str(form.get("ext_db_name", "")),
                ext_user=str(form.get("ext_user", "")),
                ext_password=str(form.get("ext_password", "")),
            )
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "create_folder":
            ok, msg = create_folder(cur_dir, str(form.get("folder_name", "")))
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "create_file":
            ok, msg = create_file(
                cur_dir,
                str(form.get("file_name", "")),
                template=str(form.get("file_template", "blank")),
            )
            notice, error = (msg, "") if ok else ("", msg)
            if ok and form.get("open_editor"):
                fname = str(form.get("file_name", "")).strip().strip("/\\")
                new_rel = f"{cur_dir}/{fname}" if cur_dir else fname
                return 200, "text/html; charset=utf-8", _render_file_editor_view(user, new_rel, cur_dir, notice, error), {}
        elif action == "save_file":
            target_rel = str(form.get("target_file", ""))
            content_str = str(form.get("file_content", ""))
            ok, msg = save_file_content(target_rel, content_str)
            notice, error = (msg, "") if ok else ("", msg)
            if str(form.get("after_save", "stay")) != "close" or not ok:
                return 200, "text/html; charset=utf-8", _render_file_editor_view(user, target_rel, cur_dir, notice, error), {}
        elif action == "rename_item":
            ok, msg = rename_or_move_item(str(form.get("target_item", "")), str(form.get("new_name", "")))
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "copy_item":
            ok, msg = copy_item(str(form.get("target_item", "")), str(form.get("dest_name", "")))
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "extract_zip":
            into_sub = form.get("extract_mode") == "subfolder"
            ok, msg = extract_zip_file(str(form.get("target_item", "")), dest_rel_dir=cur_dir, into_subfolder=into_sub)
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "compress_item":
            ok, msg = compress_to_zip(str(form.get("target_item", "")), str(form.get("zip_name", "")))
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "chmod_item":
            ok, msg = chmod_item(str(form.get("target_item", "")), str(form.get("chmod_mode", "")))
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "delete_item":
            ok, msg = delete_item(str(form.get("target_item", "")))
            notice, error = (msg, "") if ok else ("", msg)
        elif action == "save_settings":
            ok, msg = save_public_html_settings(form)
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error), {}
        elif action == "add_domain_binding":
            ok, msg = add_domain_binding(
                str(form.get("bind_project", "")),
                str(form.get("bind_type", "subdomain")),
                subdomain_prefix=str(form.get("subdomain_prefix", "")),
                base_domain=str(form.get("base_domain", "")),
                custom_domain=str(form.get("custom_domain", "")),
                include_www=bool(form.get("include_www")),
                registrar=str(form.get("registrar", "custom")),
                doc_root=str(form.get("doc_root", "")),
            )
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error, preselect_project=str(form.get("bind_project", ""))), {}
        elif action == "update_domain_root":
            ok, msg = update_domain_binding_root(
                str(form.get("bind_host", "")),
                str(form.get("target_project", "")),
                doc_root=str(form.get("doc_root", "")),
            )
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error), {}
        elif action == "toggle_domain_binding":
            ok, msg = toggle_domain_binding(str(form.get("bind_host", "")))
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error), {}
        elif action == "delete_domain_binding":
            ok, msg = delete_domain_binding(str(form.get("bind_host", "")))
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error), {}
        elif action == "test_public_ipv4":
            reach = check_public_ipv4_reachability(refresh_egress=True)
            if reach.get("ok") and reach.get("inbound_ready"):
                notice = str(reach.get("summary") or "Public IPv4 checked.")
            elif reach.get("ok"):
                notice = str(reach.get("summary") or "")
            else:
                error = str(reach.get("summary") or "Public IPv4 reachability check finished.")
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error, reach_report=reach), {}
        elif action == "save_frp_relay":
            bound_hosts = [b["host"] for b in get_domain_bindings() if b.get("enabled")]
            ok, msg = save_frp_relay_config(
                str(form.get("relay_ip", "")),
                str(form.get("relay_port", "7000")),
                str(form.get("relay_token", "")),
                custom_domains=bound_hosts,
            )
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error), {}
        elif action == "install_frp_binary":
            ok, msg = install_frp_relay_binary()
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error), {}
        elif action == "start_frp_relay":
            bound_hosts = [b["host"] for b in get_domain_bindings() if b.get("enabled")]
            ok, msg = start_frp_relay(custom_domains=bound_hosts)
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error), {}
        elif action == "stop_frp_relay":
            ok, msg = stop_frp_relay()
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_settings_view(user, notice, error), {}
        elif action == "save_runtime_settings":
            from ws_compat.public_html_runtime import save_runtime_settings
            ok, msg = save_runtime_settings(form)
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=str(query.get("project", ""))), {}
        elif action == "save_project_runtime":
            from ws_compat.public_html_runtime import save_project_config
            rproj = str(form.get("runtime_project", ""))
            ok, msg = save_project_config(rproj, {
                "stack": str(form.get("proj_stack", "auto")),
                "entry_file": str(form.get("proj_entry", "")),
            })
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=rproj), {}
        elif action == "save_project_env":
            from ws_compat.public_html_runtime import save_project_env_text
            rproj = str(form.get("runtime_project", ""))
            ok, msg = save_project_env_text(rproj, str(form.get("env_content", "")))
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=rproj), {}
        elif action == "provision_project_db":
            from ws_includes.project_db import create_project_database
            rproj = str(form.get("runtime_project", ""))
            ok, msg, _ = create_project_database(
                f"pub:{rproj}",
                db_engine=str(form.get("db_engine", "sqlite")),
                db_filename=str(form.get("db_filename", "app.db")),
                initial_table=str(form.get("initial_table", "app_items")),
                ext_host=str(form.get("ext_host", "127.0.0.1")),
                ext_port=str(form.get("ext_port", "")),
                ext_db_name=str(form.get("ext_db_name", "")),
                ext_user=str(form.get("ext_user", "")),
                ext_password=str(form.get("ext_password", "")),
                test_remote=bool(form.get("test_remote")),
            )
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=rproj), {}
        elif action == "delete_project_db":
            from ws_includes.project_db import delete_project_database
            rproj = str(form.get("runtime_project", ""))
            ok, msg = delete_project_database(str(form.get("proj_db", "")))
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=rproj), {}
        elif action == "run_build_task":
            from ws_compat.public_html_runtime import run_project_build_task
            rproj = str(form.get("runtime_project", ""))
            ok, msg, task_out = run_project_build_task(rproj, str(form.get("task_kind", "")))
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=rproj, task_output=task_out), {}
        elif action == "start_project_service":
            from ws_compat.public_html_runtime import start_project_service
            rproj = str(form.get("runtime_project", ""))
            port_raw = str(form.get("proxy_port", "0") or "0").strip()
            port_val = int(port_raw) if port_raw.isdigit() else 0
            ok, msg = start_project_service(rproj, str(form.get("start_cmd", "")), port_val)
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=rproj), {}
        elif action == "stop_project_service":
            from ws_compat.public_html_runtime import stop_project_service
            rproj = str(form.get("runtime_project", ""))
            ok, msg = stop_project_service(rproj)
            notice, error = (msg, "") if ok else ("", msg)
            return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=rproj), {}

    # 3. Tabs or Code Editor View
    if query.get("tab") == "settings":
        reach_q = check_public_ipv4_reachability(refresh_egress=True) if query.get("test_ipv4") == "1" else None
        return 200, "text/html; charset=utf-8", _render_settings_view(
            user,
            notice,
            error,
            preselect_project=str(query.get("bind_project", "")),
            reach_report=reach_q,
        ), {}

    if query.get("tab") == "runtime":
        return 200, "text/html; charset=utf-8", _render_runtime_view(user, notice, error, selected_project=str(query.get("project", ""))), {}

    if query.get("edit"):
        return 200, "text/html; charset=utf-8", _render_file_editor_view(user, query["edit"], cur_dir, notice, error), {}

    # 5. Main cPanel File Manager View
    ok_list, entries, cur_dir = list_directory_entries(cur_dir)
    if not ok_list:
        cur_dir = ""
        _, entries, cur_dir = list_directory_entries("")

    cfg = get_public_html_settings()
    mode = cfg.get("serving_mode", "hybrid")
    mount_prefix = cfg.get("mount_prefix", "/public_html")
    live_dir_url = get_project_live_url(cur_dir, is_dir=True, cfg=cfg)

    mode_badge = {
        "hybrid": f"Hybrid ({mount_prefix})",
        "primary_root": "Primary Root (/)",
        "project_root": f"Mount ({cfg.get('default_project') or 'Root'})",
    }.get(mode, mode)

    # Breadcrumbs
    crumb_parts = ['<a href="/ws-admin/public-html" style="font-weight:700;color:#0f172a;text-decoration:none;">public_html</a>']
    if cur_dir:
        acc = []
        for part in cur_dir.split("/"):
            acc.append(part)
            acc_str = "/".join(acc)
            crumb_parts.append(f'<a href="{esc_url(_admin_dir_url(acc_str))}" style="color:#0369a1;text-decoration:none;">{esc_html(part)}</a>')
    breadcrumb_html = ' <span style="color:#94a3b8;">/</span> '.join(crumb_parts)

    up_dir = "/".join(cur_dir.split("/")[:-1]) if cur_dir else ""
    up_btn = (
        f'<a href="{esc_url(_admin_dir_url(up_dir))}" class="ws-btn ws-btn-sm">{ui_icon("up", 12)} Up Level</a>'
        if cur_dir
        else '<span class="ws-muted mono" style="font-size:12px;">Root: /public_html</span>'
    )

    total_bytes = sum(e["size_bytes"] for e in entries)
    dir_count = sum(1 for e in entries if e["is_dir"])
    file_count = len(entries) - dir_count

    all_bindings = get_domain_bindings()
    bindings_by_project: dict[str, list[dict[str, Any]]] = {}
    for b in all_bindings:
        bindings_by_project.setdefault(b["project"], []).append(b)

    from ws_includes.project_db import list_project_databases
    from ws_compat.public_html_runtime import detect_available_runtimes, list_managed_services

    fm_dbs_by_proj: dict[str, list[dict[str, Any]]] = {}
    for pdb in list_project_databases(scope_filter="public_html"):
        pkey = str(pdb.get("project_key") or "")
        if pkey.startswith("pub:"):
            fm_dbs_by_proj.setdefault(pkey[len("pub:"):], []).append(pdb)

    detected_rt = {r["key"]: r for r in detect_available_runtimes()}
    active_services = list_managed_services()
    running_svc_count = sum(1 for s in active_services if s.get("running"))
    ready_rt_count = sum(1 for r in detected_rt.values() if r.get("available"))

    polyglot_cards_html = ""
    featured_langs = [
        ("php", "PHP"),
        ("python", "Python"),
        ("nodejs", "Node.js"),
        ("typescript_bun", "TypeScript"),
        ("go", "Go"),
        ("ruby", "Ruby"),
    ]
    first_proj_folder = next((e["rel_path"] for e in entries if e["is_dir"]), "")
    rt_manage_href = (
        f"/ws-admin/public-html?tab=runtime&project={quote(first_proj_folder)}"
        if first_proj_folder
        else "/ws-admin/public-html?tab=runtime"
    )
    for rkey, rname in featured_langs:
        rinfo = detected_rt.get(rkey, {})
        is_avail = bool(rinfo.get("available"))
        if is_avail:
            rstatus = f'<span class="ws-status-label ws-status-ok">{ui_icon("check", 12, "#15803d")} Ready</span>'
        elif rkey == "php":
            rstatus = f'<span class="ws-status-label ws-status-info">{ui_icon("server", 12, "#0369a1")} Bridge</span>'
        else:
            rstatus = f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} Standby</span>'
        polyglot_cards_html += f"""
        <a href="{esc_url(rt_manage_href)}" class="ws-card" style="padding:12px 14px;display:flex;align-items:center;justify-content:space-between;gap:10px;text-decoration:none;color:inherit;">
          <div style="display:flex;align-items:center;gap:10px;min-width:0;">
            {tech_icon(rkey, 28)}
            <div style="min-width:0;">
              <div style="font-weight:700;font-size:13.5px;color:#0f172a;">{esc_html(rname)}</div>
              <div class="ws-muted mono" style="font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc_html(str(rinfo.get('version') or 'Auto-detect')[:24])}</div>
            </div>
          </div>
          {rstatus}
        </a>
        """

    fm_domain_rows = ""
    for b in all_bindings[:5]:
        b_state = (
            f'<span class="ws-status-label ws-status-ok">{ui_icon("check", 12, "#15803d")} Active</span>'
            if b["enabled"]
            else f'<span class="ws-status-label ws-status-muted">{ui_icon("pause", 12, "#64748b")} Paused</span>'
        )
        fm_domain_rows += (
            f'<tr>'
            f'<td><div style="display:flex;align-items:center;gap:7px;">{registrar_icon(b.get("registrar", "custom"), 15)} <strong class="mono" style="font-size:12.5px;">{esc_html(b["host"])}</strong></div></td>'
            f'<td class="mono" style="font-size:12px;">public_html/{esc_html(b["project"] or "")}</td>'
            f'<td>{b_state}</td>'
            f'<td><a href="/?ws_pub_host={quote(b["host"])}" target="_blank" class="ws-btn ws-btn-sm">{ui_icon("external", 12)} Visit</a></td>'
            f'</tr>'
        )
    if not fm_domain_rows:
        fm_domain_rows = '<tr><td colspan="4" class="ws-muted" style="text-align:center;padding:16px;">No custom domains bound yet. Connect a domain above or in cPanel &amp; Domains.</td></tr>'

    rows = ""
    for e in entries:
        rel_p = e["rel_path"]
        proj_bindings = bindings_by_project.get(rel_p, []) if e["is_dir"] else []
        proj_dbs_here = fm_dbs_by_proj.get(rel_p, []) if e["is_dir"] else []
        domain_badges = "".join(
            f'<span class="ws-status-label {"ws-status-ok" if b["enabled"] else "ws-status-muted"} mono" style="font-size:11px;">'
            f'{registrar_icon(b.get("registrar", "custom"), 12)} {esc_html(b["host"])}</span>'
            for b in proj_bindings[:2]
        )
        db_badges = "".join(
            f'<a href="/ws-admin/database?tab=projects&ctx=public-html&proj_db={quote(d["db_id"])}" class="ws-status-label ws-status-info mono" style="font-size:11px;text-decoration:none;">'
            f'{ui_icon("database", 12, "#0369a1")} {esc_html(d["db_name"])} ({d["table_count"]} tbl)</a>'
            if d.get("browsable")
            else f'<span class="ws-status-label ws-status-warn mono" style="font-size:11px;">{ui_icon("database", 12, "#b45309")} {esc_html(d["engine"].upper())}</span>'
            for d in proj_dbs_here[:1]
        )
        item_icon = file_type_icon(e["name"], is_dir=e["is_dir"], is_zip=e["is_zip"], size=20)
        name_html = (
            f'<a href="{esc_url(_admin_dir_url(rel_p))}" style="display:inline-flex;align-items:center;gap:8px;font-weight:700;color:#0f172a;text-decoration:none;">'
            f'{item_icon} <span>{esc_html(e["name"])}/</span></a>'
            if e["is_dir"]
            else f'<span style="display:inline-flex;align-items:center;gap:8px;font-weight:600;color:#0f172a;">{item_icon} <span>{esc_html(e["name"])}</span></span>'
        )
        ext_txt = "Folder" if e["is_dir"] else ("ZIP" if e["is_zip"] else (Path(e["name"]).suffix.lstrip(".").upper() or "File"))
        type_meta = f'<span class="ws-muted mono" style="font-size:11px;">{esc_html(ext_txt)}</span>'

        # Primary compact actions + crisp Dropdown menu
        primary_btns: list[str] = []
        menu_items: list[str] = []

        if e["is_dir"]:
            primary_btns.append(f'<a href="{esc_url(_admin_dir_url(rel_p))}" class="ws-btn ws-btn-sm">{ui_icon("folder-open", 12)} Open</a>')
            primary_btns.append(f'<a href="{esc_url(e["live_url"])}" target="_blank" class="ws-btn ws-btn-sm ws-btn-dark">{ui_icon("external", 12)} View</a>')
            menu_items.append(f'<a href="/ws-admin/public-html?tab=runtime&project={quote(rel_p)}" class="ws-action-item">{ui_icon("terminal", 14, "#0284c7")} Runtime &amp; Builds</a>')
            first_browsable_pub = next((d for d in proj_dbs_here if d.get("browsable")), None)
            if first_browsable_pub:
                menu_items.append(f'<a href="/ws-admin/database?tab=projects&ctx=public-html&proj_db={quote(first_browsable_pub["db_id"])}" class="ws-action-item">{ui_icon("database", 14, "#15803d")} Project DB ({len(proj_dbs_here)})</a>')
            else:
                menu_items.append(f'<a href="/ws-admin/database?tab=projects&ctx=public-html&target={quote("pub:" + rel_p)}" class="ws-action-item">{ui_icon("database", 14, "#475569")} + Provision Database</a>')
            menu_items.append(f'<a href="/ws-admin/public-html?tab=settings&bind_project={quote(rel_p)}" class="ws-action-item">{ui_icon("globe", 14, "#475569")} Bind Custom Domain</a>')
        elif e["is_editable"]:
            primary_btns.append(f'<a href="{esc_url(_admin_dir_url(cur_dir, f"edit={quote(rel_p)}"))}" class="ws-btn ws-btn-sm ws-btn-primary">{ui_icon("edit", 12)} Edit</a>')
            primary_btns.append(f'<a href="{esc_url(e["live_url"])}" target="_blank" class="ws-btn ws-btn-sm ws-btn-dark">{ui_icon("external", 12)} View</a>')
        elif e["is_zip"]:
            primary_btns.append(
                f'<form method="post" action="{esc_url(_admin_dir_url(cur_dir))}" style="display:inline;margin:0;">'
                f'<input type="hidden" name="action" value="extract_zip" />'
                f'<input type="hidden" name="current_dir" value="{esc_attr(cur_dir)}" />'
                f'<input type="hidden" name="target_item" value="{esc_attr(rel_p)}" />'
                f'<input type="hidden" name="extract_mode" value="here" />'
                f'<button type="submit" class="ws-btn ws-btn-sm ws-btn-primary">Extract</button>'
                f'</form>'
            )
            menu_items.append(
                f'<form method="post" action="{esc_url(_admin_dir_url(cur_dir))}" style="margin:0;">'
                f'<input type="hidden" name="action" value="extract_zip" />'
                f'<input type="hidden" name="current_dir" value="{esc_attr(cur_dir)}" />'
                f'<input type="hidden" name="target_item" value="{esc_attr(rel_p)}" />'
                f'<input type="hidden" name="extract_mode" value="subfolder" />'
                f'<button type="submit" class="ws-action-item">{ui_icon("folder", 14, "#475569")} Extract into Subfolder</button>'
                f'</form>'
            )
        else:
            primary_btns.append(f'<a href="{esc_url(e["live_url"])}" target="_blank" class="ws-btn ws-btn-sm ws-btn-dark">{ui_icon("external", 12)} View</a>')

        if not e["is_dir"]:
            menu_items.append(f'<a href="{esc_url(_admin_dir_url(cur_dir, f"download={quote(rel_p)}"))}" class="ws-action-item">{ui_icon("download", 14, "#475569")} Download File</a>')

        menu_items.append(f'<button type="button" class="ws-action-item" onclick="wsOpenAction(\'rename\', \'{esc_attr(rel_p)}\', \'{esc_attr(e["name"])}\')">{ui_icon("edit", 14, "#475569")} Rename / Move</button>')
        menu_items.append(f'<button type="button" class="ws-action-item" onclick="wsOpenAction(\'compress\', \'{esc_attr(rel_p)}\', \'{esc_attr(e["name"])}.zip\')">{ui_icon("box", 14, "#475569")} Compress (.zip)</button>')
        menu_items.append(f'<button type="button" class="ws-action-item" onclick="wsOpenAction(\'chmod\', \'{esc_attr(rel_p)}\', \'{esc_attr(e["perms"])}\')">{ui_icon("lock", 14, "#475569")} Chmod ({esc_html(e["perms"])})</button>')
        menu_items.append(
            f'<form method="post" action="{esc_url(_admin_dir_url(cur_dir))}" style="margin:0;">'
            f'<input type="hidden" name="action" value="delete_item" />'
            f'<input type="hidden" name="current_dir" value="{esc_attr(cur_dir)}" />'
            f'<input type="hidden" name="target_item" value="{esc_attr(rel_p)}" />'
            f'<button type="submit" class="ws-action-item is-danger">{ui_icon("trash", 14, "#dc2626")} Delete</button>'
            f'</form>'
        )

        rows += f"""
        <tr class="ws-fm-row" data-name="{esc_attr(e['name'].lower())}">
          <td>
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
              {name_html}
              {type_meta}
              {domain_badges}
              {db_badges}
            </div>
            <div class="ws-muted mono" style="font-size:11.5px;margin-top:2px;">public_html/{esc_html(rel_p)}</div>
          </td>
          <td class="mono tabular-nums" style="white-space:nowrap;">{esc_html(e['size_label'])}</td>
          <td class="mono" style="white-space:nowrap;">{esc_html(e['modified'])}</td>
          <td>
            <button type="button" class="mono" style="background:#f1f5f9;border:1px solid #cbd5e1;border-radius:4px;padding:2px 7px;font-size:12px;cursor:pointer;" onclick="wsOpenAction('chmod', '{esc_attr(rel_p)}', '{esc_attr(e['perms'])}')">{esc_html(e['perms'])}</button>
          </td>
          <td>
            <div style="display:flex;gap:6px;align-items:center;">
              {''.join(primary_btns)}
              <details class="ws-action-menu">
                <summary class="ws-btn ws-btn-sm" style="padding:5px 9px;" title="More actions">▾</summary>
                <div class="ws-action-dropdown">
                  {''.join(menu_items)}
                </div>
              </details>
            </div>
          </td>
        </tr>
        """

    if not rows:
        rows = f'<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:36px;">Folder <code class="mono">public_html/{esc_html(cur_dir)}</code> is empty. Use <strong>+ File</strong>, <strong>+ Folder</strong>, or <strong>Upload</strong> above to add projects, code, or ZIP archives.</td></tr>'

    reg_opts_fm = "".join(
        f'<option value="{esc_attr(rk)}">{esc_html(rv["label"])}</option>'
        for rk, rv in DOMAIN_REGISTRARS.items()
    )
    all_pub_folders = list_all_folders()
    fm_folder_opts = '<option value="">(Root: public_html/)</option>' + "".join(
        f'<option value="{esc_attr(f)}">public_html/{esc_html(f)}</option>'
        for f in all_pub_folders
    )

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">{ui_icon('globe', 22, '#0284c7')} Public html — cPanel File Manager &amp; Polyglot Hosting</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Create isolated project folders, edit source files, launch React/Laravel/Node/Python apps, and map registrar domains.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
        <span class="ws-status-label ws-status-info mono">{ui_icon('server', 13, '#0369a1')} {esc_html(mode_badge)}</span>
        <a href="{esc_url(live_dir_url)}" target="_blank" class="ws-btn ws-btn-dark">{ui_icon('external', 14)} Open Live URL</a>
      </div>
    </div>

    {public_html_subnav_tabs("files", cur_dir)}

    <div class="ws-grid-3" style="margin-bottom:18px;">
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Directory Contents</div>
          <div class="tabular-nums" style="font-size:20px;font-weight:800;margin-top:4px;">{dir_count} folders · {file_count} files</div>
          <div class="ws-muted mono tabular-nums" style="font-size:11.5px;margin-top:2px;">Total size: {_format_size(total_bytes)}</div>
        </div>
        <div class="ws-icon-box" style="background:#eff6ff;color:#0284c7;">{ui_icon('folder-open', 20, '#0284c7')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Polyglot Engines Ready</div>
          <div class="tabular-nums" style="font-size:20px;font-weight:800;margin-top:4px;">{ready_rt_count} detected</div>
          <div class="ws-muted tabular-nums" style="font-size:11.5px;margin-top:2px;">{running_svc_count} live managed server{'s' if running_svc_count != 1 else ''}</div>
        </div>
        <div class="ws-icon-box" style="background:#f0fdf4;color:#15803d;">{ui_icon('terminal', 20, '#15803d')}</div>
      </div>
      <div class="ws-card" style="display:flex;justify-content:space-between;align-items:center;padding:14px 18px;">
        <div>
          <div class="ws-muted" style="font-size:12.5px;font-weight:600;">Domain Bindings</div>
          <div class="tabular-nums" style="font-size:20px;font-weight:800;margin-top:4px;">{len(all_bindings)} hosts</div>
          <div class="ws-muted" style="font-size:11.5px;margin-top:2px;">Per-folder DNS &amp; document roots</div>
        </div>
        <div class="ws-icon-box" style="background:#fff7ed;color:#b45309;">{ui_icon('globe', 20, '#b45309')}</div>
      </div>
    </div>

    <!-- cPanel Toolbar -->
    <div class="ws-card" style="padding:14px 18px;margin-bottom:16px;">
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;">
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="ws-btn ws-btn-primary ws-btn-sm" onclick="wsTogglePanel('panel_new_project')">{ui_icon('plus', 13)} New Project</button>
          <button type="button" class="ws-btn ws-btn-sm" onclick="wsTogglePanel('panel_new_file')">{ui_icon('file-code', 13)} + File</button>
          <button type="button" class="ws-btn ws-btn-sm" onclick="wsTogglePanel('panel_new_folder')">{ui_icon('folder', 13)} + Folder</button>
          <button type="button" class="ws-btn ws-btn-dark ws-btn-sm" onclick="wsTogglePanel('panel_upload')">{ui_icon('upload', 13)} Upload</button>
          {('<a href="/public_html/demo-live-suite/" target="_blank" class="ws-btn ws-btn-sm">' + ui_icon('external', 13) + ' Live Demo</a>') if (get_public_html_dir() / "demo-live-suite" / "app.py").is_file() else ''}
        </div>
        <div style="display:flex;align-items:center;gap:8px;">
          <input id="ws_fm_search" type="search" class="ws-input" style="width:205px;padding:5px 10px;font-size:12.5px;" placeholder="Filter files & folders..." oninput="wsFilterFmRows(this.value)" />
        </div>
      </div>

      <!-- Inline Drawer: + New Project in Isolated Folder -->
      <div id="panel_new_project" style="display:none;margin-top:14px;padding-top:14px;border-top:1px solid var(--ws-border);">
        <form method="post" action="{esc_url(_admin_dir_url(cur_dir))}">
          <input type="hidden" name="action" value="create_project_in_folder" />
          <input type="hidden" name="current_dir" value="{esc_attr(cur_dir)}" />
          <div class="ws-grid-3" style="margin-bottom:12px;">
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Project Folder Name (e.g. shop-api or clients/portal)</label>
              <input type="text" name="project_folder" class="ws-input mono" placeholder="my-project" required />
            </div>
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Framework / Stack</label>
              <select name="project_stack" class="ws-select">
                <option value="html5">HTML5 / CSS / JS Static Site</option>
                <option value="php">PHP Application (index.php)</option>
                <option value="laravel">Laravel MVC + Blade Bridge</option>
                <option value="react">React 18 + Vite SPA (with dist/)</option>
                <option value="nodejs">Node.js HTTP / API Server (server.js)</option>
                <option value="python">Python Microservice (app.py)</option>
              </select>
            </div>
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Document Root Subfolder (optional)</label>
              <input type="text" name="project_doc_root" class="ws-input mono" placeholder="auto, or dist / public / build" />
            </div>
          </div>
          <div class="ws-grid-3" style="align-items:end;margin-bottom:12px;">
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Domain Company / Registrar</label>
              <select name="project_registrar" class="ws-select">{reg_opts_fm}</select>
            </div>
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Assign Domain / Subdomain (optional)</label>
              <input type="text" name="project_domain" class="ws-input mono" placeholder="e.g. shop.mybrand.com or api.localhost" />
            </div>
            <div class="ws-field" style="margin:0;">
              <label class="ws-label">Binding Mode</label>
              <select name="project_bind_type" class="ws-select">
                <option value="domain">External / Custom Domain</option>
                <option value="subdomain">Subdomain</option>
              </select>
            </div>
          </div>
          <div style="padding:10px 12px;background:#f8fafc;border:1px solid var(--ws-border);border-radius:8px;margin-bottom:12px;">
            <div style="margin-bottom:8px;">
              <label style="display:flex;align-items:center;gap:6px;font-weight:700;font-size:13px;">
                <input type="checkbox" name="project_auto_db" value="1" checked /> Create &amp; wire isolated Project Database on run
              </label>
            </div>
            <div class="ws-grid-3">
              <div class="ws-field" style="margin:0;">
                <label class="ws-label">Database Engine</label>
                <select id="ws_pub_new_db_eng" name="project_db_engine" class="ws-select" onchange="wsTogglePubNewDb()">
                  <option value="sqlite">SQLite (app.db)</option>
                  <option value="mysql">External MySQL</option>
                  <option value="postgresql">External PostgreSQL</option>
                  <option value="mariadb">External MariaDB</option>
                  <option value="none">No Database</option>
                </select>
              </div>
              <div id="ws_pub_new_db_sql_a" class="ws-field" style="margin:0;">
                <label class="ws-label">DB Filename</label>
                <input type="text" name="project_db_filename" value="app.db" class="ws-input mono" placeholder="app.db" />
              </div>
              <div id="ws_pub_new_db_sql_b" class="ws-field" style="margin:0;">
                <label class="ws-label">Starter Table</label>
                <input type="text" name="project_db_table" value="app_items" class="ws-input mono" placeholder="app_items" />
              </div>
            </div>
            <div id="ws_pub_new_db_ext" style="display:none;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin-top:8px;">
              <input type="text" name="ext_host" value="127.0.0.1" class="ws-input mono" placeholder="Host" />
              <input type="text" name="ext_port" class="ws-input mono" placeholder="Port" />
              <input type="text" name="ext_db_name" class="ws-input mono" placeholder="Database Name" />
              <input type="text" name="ext_user" class="ws-input mono" placeholder="Username" />
              <input type="password" name="ext_password" class="ws-input mono" placeholder="Password" />
            </div>
          </div>
          <div style="display:flex;gap:16px;flex-wrap:wrap;align-items:center;justify-content:space-between;">
            <div style="display:flex;gap:16px;flex-wrap:wrap;font-size:13px;">
              <label style="display:flex;align-items:center;gap:6px;font-weight:600;">
                <input type="checkbox" name="auto_start" value="1" checked /> Start Node.js server immediately
              </label>
              <label style="display:flex;align-items:center;gap:6px;font-weight:600;">
                <input type="checkbox" name="set_primary_root" value="1" /> Mount as Main Domain Root (/)
              </label>
            </div>
            <button type="submit" class="ws-btn ws-btn-primary">Create &amp; Run Project in Folder</button>
          </div>
        </form>
      </div>

      <!-- Inline Drawer: + New File -->
      <div id="panel_new_file" style="display:none;margin-top:14px;padding-top:14px;border-top:1px solid var(--ws-border);">
        <form method="post" action="{esc_url(_admin_dir_url(cur_dir))}" style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;">
          <input type="hidden" name="action" value="create_file" />
          <input type="hidden" name="current_dir" value="{esc_attr(cur_dir)}" />
          <div style="min-width:220px;flex:1;">
            <label class="ws-label">New File Name</label>
            <input type="text" name="file_name" class="ws-input mono" placeholder="index.html, app.py, server.js, main.c, index.php" required />
          </div>
          <div style="min-width:210px;">
            <label class="ws-label">Starter Template</label>
            <select name="file_template" class="ws-select">
              <option value="blank">Blank File</option>
              <option value="html5">HTML5 Page</option>
              <option value="python">Python App (app.py)</option>
              <option value="nodejs">Node.js API Server (server.js)</option>
              <option value="typescript">TypeScript / Bun (.ts)</option>
              <option value="php">PHP Script (.php)</option>
              <option value="c">C Program (main.c)</option>
              <option value="cpp">C++ Program (main.cpp)</option>
              <option value="perl">Perl Script (.pl)</option>
              <option value="css">CSS Stylesheet</option>
              <option value="js">Browser JavaScript (.js)</option>
              <option value="json">JSON Config</option>
              <option value="htaccess">.htaccess Directives</option>
            </select>
          </div>
          <label style="display:flex;align-items:center;gap:6px;padding-bottom:8px;font-size:13px;">
            <input type="checkbox" name="open_editor" value="1" checked /> Open in Editor
          </label>
          <button type="submit" class="ws-btn ws-btn-primary">Create File</button>
        </form>
      </div>

      <!-- Inline Drawer: + New Folder -->
      <div id="panel_new_folder" style="display:none;margin-top:14px;padding-top:14px;border-top:1px solid var(--ws-border);">
        <form method="post" action="{esc_url(_admin_dir_url(cur_dir))}" style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;">
          <input type="hidden" name="action" value="create_folder" />
          <input type="hidden" name="current_dir" value="{esc_attr(cur_dir)}" />
          <div style="min-width:240px;flex:1;">
            <label class="ws-label">New Folder Name (inside public_html{('/' + esc_html(cur_dir)) if cur_dir else ''})</label>
            <input type="text" name="folder_name" class="ws-input mono" placeholder="my-software-app" required />
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">Create Folder</button>
        </form>
      </div>

      <!-- Inline Drawer: Upload Files -->
      <div id="panel_upload" style="display:none;margin-top:14px;padding-top:14px;border-top:1px solid var(--ws-border);">
        <form method="post" action="{esc_url(_admin_dir_url(cur_dir))}" enctype="multipart/form-data" style="display:flex;gap:12px;flex-wrap:wrap;align-items:center;">
          <input type="hidden" name="action" value="upload_project" />
          <input type="hidden" name="current_dir" value="{esc_attr(cur_dir)}" />
          <input type="file" name="project_file" multiple required />
          <label style="display:flex;align-items:center;gap:6px;font-size:13px;">
            <input type="checkbox" name="auto_extract" value="1" {"checked" if cfg.get("auto_extract_zip") else ""} /> Auto-extract .zip archives
          </label>
          <button type="submit" class="ws-btn ws-btn-primary">Upload to Current Folder</button>
        </form>
      </div>

      <!-- Dynamic Action Drawer: Rename / Move / Copy / Compress / Chmod -->
      <div id="panel_item_action" style="display:none;margin-top:14px;padding-top:14px;border-top:1px solid var(--ws-border);">
        <form id="ws_item_action_form" method="post" action="{esc_url(_admin_dir_url(cur_dir))}" style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;">
          <input type="hidden" name="action" id="ws_act_type" value="" />
          <input type="hidden" name="current_dir" value="{esc_attr(cur_dir)}" />
          <input type="hidden" name="target_item" id="ws_act_target" value="" />
          <div style="min-width:260px;flex:1;">
            <label id="ws_act_label" class="ws-label">Value</label>
            <input type="text" id="ws_act_input" name="new_name" class="ws-input mono" value="" required />
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">Apply</button>
          <button type="button" class="ws-btn" onclick="document.getElementById('panel_item_action').style.display='none';">Cancel</button>
        </form>
      </div>
    </div>

    <!-- Breadcrumb Bar -->
    <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;background:#fff;border:1px solid var(--ws-border);border-radius:8px;padding:10px 16px;margin-bottom:16px;">
      <div class="mono" style="font-size:13px;display:flex;align-items:center;gap:6px;">{ui_icon('folder-open', 16, '#d97706')} {breadcrumb_html}</div>
      <div>{up_btn}</div>
    </div>

    <!-- Directory Table -->
    <div class="ws-table-wrap" style="margin-bottom:22px;overflow:visible;">
      <table class="ws-table">
        <thead>
          <tr>
            <th>Name</th>
            <th>Size</th>
            <th>Last Modified</th>
            <th>Perms</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
    </div>

    <!-- Interactive Lower Hosting Workspace: Runtimes & Domains -->
    <div class="ws-card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;padding-bottom:12px;margin-bottom:16px;border-bottom:1px solid var(--ws-border);">
        <div class="ws-segmented" role="tablist" aria-label="Hosting workspace">
          <button type="button" id="ws_fm_tab_rt" class="ws-seg-btn is-active" onclick="wsFmLowerTab('rt')">{ui_icon('terminal', 13)} Polyglot Runtimes</button>
          <button type="button" id="ws_fm_tab_dom" class="ws-seg-btn" onclick="wsFmLowerTab('dom')">{ui_icon('globe', 13)} Domain Bindings ({len(all_bindings)})</button>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <a href="{esc_url(rt_manage_href)}" class="ws-btn ws-btn-dark ws-btn-sm">{ui_icon('play', 12)} Manage Runtimes</a>
          <a href="/ws-admin/database?tab=projects&ctx=public-html" class="ws-btn ws-btn-sm">{ui_icon('database', 12)} Project DBs</a>
          <a href="/ws-admin/public-html?tab=settings" class="ws-btn ws-btn-sm">{ui_icon('sliders', 12)} Domain Settings</a>
        </div>
      </div>

      <div id="ws_fm_lower_rt">
        <div class="ws-grid-3">
          {polyglot_cards_html}
        </div>
      </div>

      <div id="ws_fm_lower_dom" style="display:none;">
        <form method="post" action="/ws-admin/public-html?tab=settings" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:10px;align-items:end;padding-bottom:14px;margin-bottom:14px;border-bottom:1px solid var(--ws-border);">
          <input type="hidden" name="action" value="add_domain_binding" />
          <input type="hidden" name="bind_type" value="domain" />
          <div class="ws-field" style="margin:0;">
            <label class="ws-label">Project Folder</label>
            <select name="bind_project" class="ws-select mono">{fm_folder_opts}</select>
          </div>
          <div class="ws-field" style="margin:0;">
            <label class="ws-label">Domain Company</label>
            <select name="registrar" class="ws-select">{reg_opts_fm}</select>
          </div>
          <div class="ws-field" style="margin:0;">
            <label class="ws-label">Domain / Subdomain</label>
            <input type="text" name="custom_domain" class="ws-input mono" placeholder="e.g. app.yourdomain.com" required />
          </div>
          <div>
            <button type="submit" class="ws-btn ws-btn-dark" style="width:100%;">{ui_icon('plus', 13)} Add Domain</button>
          </div>
        </form>
        <div class="ws-table-wrap">
          <table class="ws-table">
            <thead><tr><th>Bound Domain</th><th>Target Folder</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>{fm_domain_rows}</tbody>
          </table>
        </div>
      </div>
    </div>

    <script>
      function wsFilterFmRows(q) {{
        var val = (q || '').trim().toLowerCase();
        document.querySelectorAll('.ws-fm-row').forEach(function(tr) {{
          var nm = tr.getAttribute('data-name') || '';
          tr.style.display = (!val || nm.indexOf(val) !== -1) ? '' : 'none';
        }});
      }}
      function wsFmLowerTab(key) {{
        var rt = document.getElementById('ws_fm_lower_rt');
        var dom = document.getElementById('ws_fm_lower_dom');
        var bRt = document.getElementById('ws_fm_tab_rt');
        var bDom = document.getElementById('ws_fm_tab_dom');
        if (rt) rt.style.display = (key === 'rt') ? 'block' : 'none';
        if (dom) dom.style.display = (key === 'dom') ? 'block' : 'none';
        if (bRt) bRt.classList.toggle('is-active', key === 'rt');
        if (bDom) bDom.classList.toggle('is-active', key === 'dom');
      }}
      function wsTogglePubNewDb() {{
        var el = document.getElementById('ws_pub_new_db_eng');
        if (!el) return;
        var v = el.value;
        document.getElementById('ws_pub_new_db_sql_a').style.display = (v === 'sqlite') ? 'block' : 'none';
        document.getElementById('ws_pub_new_db_sql_b').style.display = (v === 'sqlite') ? 'block' : 'none';
        document.getElementById('ws_pub_new_db_ext').style.display = (v === 'mysql' || v === 'postgresql' || v === 'mariadb') ? 'grid' : 'none';
      }}
      function wsTogglePanel(id) {{
        ['panel_new_project', 'panel_new_file', 'panel_new_folder', 'panel_upload', 'panel_item_action'].forEach(function(pid) {{
          var el = document.getElementById(pid);
          if (!el) return;
          if (pid === id) {{
            el.style.display = (el.style.display === 'none' || !el.style.display) ? 'block' : 'none';
          }} else {{
            el.style.display = 'none';
          }}
        }});
      }}
      function wsOpenAction(kind, targetRel, defaultVal) {{
        ['panel_new_project', 'panel_new_file', 'panel_new_folder', 'panel_upload'].forEach(function(pid) {{
          var el = document.getElementById(pid);
          if (el) el.style.display = 'none';
        }});
        var box = document.getElementById('panel_item_action');
        var actType = document.getElementById('ws_act_type');
        var actTarget = document.getElementById('ws_act_target');
        var actLabel = document.getElementById('ws_act_label');
        var actInput = document.getElementById('ws_act_input');
        actTarget.value = targetRel;
        actInput.value = defaultVal || '';
        if (kind === 'rename') {{
          actType.value = 'rename_item';
          actInput.name = 'new_name';
          actLabel.textContent = 'Rename or Move "' + targetRel + '" (enter new name or folder/name inside public_html)';
        }} else if (kind === 'compress') {{
          actType.value = 'compress_item';
          actInput.name = 'zip_name';
          actLabel.textContent = 'Compress "' + targetRel + '" into ZIP filename';
        }} else if (kind === 'chmod') {{
          actType.value = 'chmod_item';
          actInput.name = 'chmod_mode';
          actLabel.textContent = 'Change Permissions (octal, e.g. 0644 or 0755) for "' + targetRel + '"';
        }}
        box.style.display = 'block';
        actInput.focus();
      }}
    </script>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Public html", "public-html", body, user, notice, error, active_submenu="files"), {}


def view_public_html_manager(
    user: dict[str, Any],
    notice: str = "",
    error: str = "",
    query: dict[str, str] | None = None,
    form: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
) -> str:
    """Backwards-compatible wrapper returning HTML string."""
    _status, _ctype, body, _hdrs = handle_public_html_admin("POST" if form else "GET", user, query or {}, form or {}, files or {})
    return body.decode("utf-8", errors="replace") if isinstance(body, bytes) else body
