"""
Workshop Source Code & Unauthenticated Route Guard (`ws_includes/source_guard.py`).

Prevents public/unauthenticated browsing of `/public-html`, `/public_html`, `/apps`,
directory trees, and raw source/configuration files, while allowing live web apps
to run cleanly on configured custom domains or subdomains.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from ws_includes.auth import current_user_can
from ws_includes.formatting import esc_html


BLOCKED_SOURCE_EXTENSIONS: frozenset[str] = frozenset({
    ".py", ".pyc", ".pyo", ".pyd", ".pyw",
    ".php", ".phtml", ".php3", ".php4", ".php5", ".php7", ".php8", ".phps",
    ".ts", ".tsx", ".jsx", ".vue", ".svelte", ".astro",
    ".rb", ".erb", ".pl", ".pm", ".cgi",
    ".go", ".rs", ".c", ".h", ".cpp", ".hpp", ".cc", ".cs",
    ".java", ".kt", ".kts", ".scala", ".swift", ".dart",
    ".sh", ".bash", ".zsh", ".fish", ".ps1", ".bat", ".cmd",
    ".sql", ".sqlite", ".sqlite3", ".db", ".db-wal", ".db-shm", ".mdb",
    ".env", ".ini", ".conf", ".cfg", ".cnf", ".toml", ".yaml", ".yml",
    ".lock", ".log", ".bak", ".old", ".orig", ".swp", ".tmp",
    ".key", ".pem", ".crt", ".jks", ".keystore", ".p12",
    ".htaccess", ".htpasswd",
})

BLOCKED_SENSITIVE_FILENAMES: frozenset[str] = frozenset({
    "package.json",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lockb",
    "composer.json",
    "composer.lock",
    "tsconfig.json",
    "jsconfig.json",
    "artisan",
    "manage.py",
    "requirements.txt",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "cargo.toml",
    "cargo.lock",
    "go.mod",
    "go.sum",
    "gemfile",
    "gemfile.lock",
    "makefile",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "server.js",
    "server.mjs",
    "server.cjs",
    "api.js",
    "handler.js",
    "ecosystem.config.js",
    "vite.config.js",
    "vite.config.ts",
    "webpack.config.js",
    "next.config.js",
    "next.config.mjs",
    "tailwind.config.js",
    "postcss.config.js",
})

BLOCKED_INTERNAL_SEGMENTS: frozenset[str] = frozenset({
    "__pycache__",
    "node_modules",
    ".pylibs",
    ".venv",
    "venv",
    "vendor",
    "ws_vendor",
    "routes",
    "resources",
    "database",
    "config",
    "android",
    "ios",
    "tests",
    "__tests__",
    "storage",
    "bootstrap",
})

BLOCKED_TOP_SOURCE_SEGMENTS: frozenset[str] = frozenset({
    "src",
})


def is_admin_console_user(current_user: Optional[dict[str, Any]]) -> bool:
    """Return True only when an authenticated administrator session is active."""
    return bool(current_user and current_user_can(current_user, "manage_options"))


def is_protected_source_path(rel_path: str) -> bool:
    """
    Return True if `rel_path` targets hidden dotfiles, internal runtime directories,
    databases, config manifests, or raw source code files that must never be
    downloaded raw over HTTP.
    """
    clean = str(rel_path or "").replace("\\", "/").strip().strip("/")
    if not clean:
        return False

    parts = [p for p in clean.split("/") if p and p != "."]
    if not parts:
        return False

    if any(p == ".." for p in parts):
        return True

    for seg in parts:
        seg_low = seg.lower()
        if seg.startswith(".") and seg_low != ".well-known":
            return True
        if seg_low in BLOCKED_INTERNAL_SEGMENTS:
            return True

    if parts[0].lower() in BLOCKED_TOP_SOURCE_SEGMENTS:
        return True

    fname = parts[-1].lower()
    if fname in BLOCKED_SENSITIVE_FILENAMES:
        return True
    if fname.endswith((".api.js", ".server.js", ".server.mjs", ".server.cjs")):
        return True
    if fname.startswith(".env"):
        return True

    ext = Path(fname).suffix.lower()
    if ext in BLOCKED_SOURCE_EXTENSIONS:
        return True

    return False


def render_locked_project_response(
    req_path: str,
    req_headers: dict[str, str] | None = None,
) -> tuple[int, str, bytes | str, dict[str, str]]:
    """Return a clean 403 Forbidden response without exposing filenames or source code."""
    accept = (req_headers or {}).get("accept", "").lower()
    hdrs = {
        "Cache-Control": "no-store, no-cache, must-revalidate",
        "X-Robots-Tag": "noindex, nofollow",
    }
    if "application/json" in accept and "text/html" not in accept:
        import json
        payload = {
            "error": "forbidden",
            "message": "Authentication required. Sign in to the Admin Console or bind a domain/subdomain to access this project.",
        }
        return 403, "application/json; charset=utf-8", json.dumps(payload), hdrs

    login_href = f"/ws-login?redirect_to={quote(req_path or '/ws-admin/')}"
    body = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex,nofollow" />
  <title>403 Forbidden — Access Restricted</title>
  <style>
    body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:#f8fafc; color:#0f172a; display:flex; align-items:center; justify-content:center; min-height:100vh; padding:20px; }}
    .card {{ max-width:480px; width:100%; background:#ffffff; border:1px solid #e2e8f0; border-radius:12px; padding:28px; box-shadow:0 8px 24px rgba(15,23,42,0.06); }}
    .badge {{ display:inline-block; font-size:11px; font-weight:700; letter-spacing:0.06em; text-transform:uppercase; color:#b91c1c; background:#fef2f2; border:1px solid #fecaca; padding:4px 10px; border-radius:6px; margin-bottom:12px; }}
    h1 {{ margin:0 0 10px; font-size:20px; font-weight:700; }}
    p {{ margin:0 0 18px; color:#475569; font-size:14px; line-height:1.55; }}
    .actions {{ display:flex; gap:10px; flex-wrap:wrap; }}
    .btn {{ display:inline-block; padding:9px 16px; border-radius:8px; font-size:13px; font-weight:600; text-decoration:none; }}
    .btn-primary {{ background:#0f172a; color:#ffffff; }}
    .btn-ghost {{ background:#f1f5f9; color:#0f172a; border:1px solid #cbd5e1; }}
    code {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; background:#f1f5f9; padding:2px 6px; border-radius:4px; font-size:12.5px; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="badge">403 Forbidden · Protected</div>
    <h1>Authentication Required</h1>
    <p>Direct browsing of protected <code class="mono">/public-html</code> and <code class="mono">/apps</code> routes is locked while signed out of the Admin Console. Sign in as an administrator, or bind a custom domain or subdomain to publish this project.</p>
    <div class="actions">
      <a href="{esc_html(login_href)}" class="btn btn-primary">Admin Login</a>
      <a href="/" class="btn btn-ghost">Return Home</a>
    </div>
  </div>
</body>
</html>"""
    return 403, "text/html; charset=utf-8", body, hdrs
