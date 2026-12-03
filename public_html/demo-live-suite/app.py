"""
Live Full-Stack Demo & Verification Workbench inside `public_html/demo-live-suite/`.
Demonstrates real Python runtime execution, persistent SQLite database CRUD,
.env configuration loading, Node.js/PHP sibling probes, and Request/Response echo.
"""

from __future__ import annotations

import hashlib
import html
import json
import platform
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _db_path(proj_dir: Path) -> Path:
    data_dir = (proj_dir / ".data").resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "demo_records.db"


def _get_conn(proj_dir: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(_db_path(proj_dir)))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS demo_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Deployment',
            owner TEXT NOT NULL DEFAULT 'Admin',
            status TEXT NOT NULL DEFAULT 'active',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )
    cnt = conn.execute("SELECT COUNT(*) FROM demo_records").fetchone()[0]
    if cnt == 0:
        now_s = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        conn.executemany(
            "INSERT INTO demo_records (title, category, owner, status, notes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    "Verify SSL & DNS A-Record Propagation",
                    "Domain Setup",
                    "Network Ops",
                    "completed",
                    "Confirmed registrar DNS guide & hostname routing inside public_html.",
                    now_s,
                ),
                (
                    "Confirm Polyglot Runtime Execution (Python + Node + PHP)",
                    "Runtime",
                    "Platform QA",
                    "active",
                    "Automated live HTTP probes validate app.py, node-probe.api.js, and probe.php.",
                    now_s,
                ),
                (
                    "Test Isolated Folder SQLite Persistence",
                    "Storage",
                    "Database Eng",
                    "active",
                    "Records added below persist across full browser reloads inside .data/demo_records.db.",
                    now_s,
                ),
            ],
        )
        conn.commit()
    return conn


def _detect_base_path(ctx: dict[str, Any]) -> tuple[str, str]:
    """Compute clean base URL path and preserved host query string across all mount modes."""
    query = ctx.get("query") or {}
    headers = ctx.get("headers") or {}
    raw_host = str(headers.get("x-forwarded-host") or headers.get("host") or "localhost:3000")

    pub_host = str(query.get("ws_pub_host") or query.get("ws_domain") or "").strip()
    if pub_host:
        return "/", f"?ws_pub_host={quote(pub_host)}"

    # Check if served via custom Host header (mapped domain)
    host_only = raw_host.split(":", 1)[0].strip().lower()
    if host_only not in ("localhost", "127.0.0.1") and not host_only.endswith(".run.app"):
        return "/", ""

    # Default folder mount under /public_html/demo-live-suite/
    return "/public_html/demo-live-suite/", ""


def _render_dashboard(ctx: dict[str, Any], conn: sqlite3.Connection) -> str:
    env_cfg = ctx.get("env") or {}
    headers = ctx.get("headers") or {}
    app_name = str(env_cfg.get("APP_NAME") or "Public HTML Verification Workbench")
    app_env = str(env_cfg.get("APP_ENV") or "production")
    proj_folder = str(env_cfg.get("PROJECT_FOLDER") or "public_html/demo-live-suite")
    active_host = str(
        (ctx.get("query") or {}).get("ws_pub_host")
        or headers.get("x-forwarded-host")
        or headers.get("host")
        or "localhost:3000"
    )
    record_count = conn.execute("SELECT COUNT(*) FROM demo_records").fetchone()[0]
    base_path, qs_suffix = _detect_base_path(ctx)
    css_href = f"{base_path}styles.css{qs_suffix}"
    js_src = f"{base_path}app.js{qs_suffix}"
    php_href = f"{base_path}probe.php{qs_suffix}"
    node_href = f"{base_path}node-probe.api.js?run=1" + (f"&{qs_suffix.lstrip('?')}" if qs_suffix else "")
    py_ver = platform.python_version()
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    cfg_json = json.dumps({"basePath": base_path, "qsSuffix": qs_suffix})

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(app_name)}</title>
  <link rel="stylesheet" href="{_esc(css_href)}" />
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <a href="#overview" class="brand-mark">Public html Workbench</a>
      <nav class="nav-links" aria-label="Sections">
        <a href="#overview">Overview</a>
        <a href="#checks">Engine Checks</a>
        <a href="#database">Live Database</a>
        <a href="#echo">Request Echo</a>
      </nav>
      <div class="nav-action">
        <button type="button" id="run-checks-btn" class="btn btn-primary btn-sm">Run Verification</button>
      </div>
    </div>
  </header>

  <main class="container">
    <section id="overview" class="hero">
      <div>
        <p class="hero-kicker">{_esc(proj_folder)} · Environment: {_esc(app_env)} · Rendered {_esc(now_utc)}</p>
        <h1 class="hero-title">{_esc(app_name)}</h1>
        <p class="hero-desc">
          Live interactive verification project inside <code class="mono">{_esc(proj_folder)}</code>. Every check below executes
          against real Python, Node.js, PHP, and SQLite endpoints inside this isolated folder.
        </p>
      </div>
      <div class="hero-links">
        <a href="{_esc(php_href)}" target="_blank" class="btn btn-sm">Inspect PHP Probe ↗</a>
        <a href="{_esc(node_href)}" target="_blank" class="btn btn-sm">Inspect Node JSON ↗</a>
        <a href="/ws-admin/public-html?dir=demo-live-suite" class="btn btn-sm">Open File Manager</a>
      </div>
    </section>

    <section class="metrics-strip" aria-label="Runtime overview">
      <div class="metric-cell">
        <div class="metric-label">Python &amp; SQLite</div>
        <div class="metric-value mono">v{_esc(py_ver)} / {_esc(sqlite3.sqlite_version)}</div>
        <div class="metric-sub">Native WSGI/Handler active</div>
      </div>
      <div class="metric-cell">
        <div class="metric-label">Automated Self-Tests</div>
        <div class="metric-value tabular" id="kpi-checks-passed">Running...</div>
        <div class="metric-sub">Live HTTP verification suite</div>
      </div>
      <div class="metric-cell">
        <div class="metric-label">Stored SQLite Records</div>
        <div class="metric-value tabular" id="kpi-records">{record_count}</div>
        <div class="metric-sub mono">.data/demo_records.db (protected)</div>
      </div>
      <div class="metric-cell">
        <div class="metric-label">Active Request Host</div>
        <div class="metric-value mono" title="{_esc(active_host)}">{_esc(active_host)}</div>
        <div class="metric-sub mono">Mount: {_esc(base_path)}</div>
      </div>
    </section>

    <section id="checks" class="section-card">
      <div class="section-head">
        <div>
          <h2 class="section-title">01. Live Polyglot &amp; Security Self-Checks</h2>
          <p class="section-subtitle">Real HTTP requests issued from your browser to scripts and protected files inside this public_html folder.</p>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <a href="/ws-admin/public-html?tab=settings" class="btn btn-sm">Domain &amp; Root Settings</a>
        </div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Verification Check</th>
              <th>Endpoint</th>
              <th>Result</th>
              <th>Live Server Response</th>
              <th class="num-col">Latency</th>
            </tr>
          </thead>
          <tbody id="checks-tbody"></tbody>
        </table>
      </div>
    </section>

    <section id="database" class="section-card">
      <div class="section-head">
        <div>
          <h2 class="section-title">02. Persistent SQLite Operations Ledger</h2>
          <p class="section-subtitle">Add, filter, toggle, or delete entries below. All writes commit to SQLite on disk inside this project folder and survive full page reloads.</p>
        </div>
      </div>

      <div id="task-notice" class="notice-bar" hidden></div>

      <div class="workspace-grid">
        <div class="panel-divider">
          <form id="create-record-form">
            <div class="field">
              <label for="rec-title">Entry Title</label>
              <input id="rec-title" name="title" type="text" class="input" placeholder="e.g. Verified live custom domain route" required />
            </div>
            <div class="field">
              <label for="rec-category">Category</label>
              <select id="rec-category" name="category" class="select">
                <option value="Runtime">Runtime</option>
                <option value="Domain Setup">Domain Setup</option>
                <option value="Storage">Storage</option>
                <option value="Deployment">Deployment</option>
              </select>
            </div>
            <div class="field">
              <label for="rec-owner">Verified By</label>
              <input id="rec-owner" name="owner" type="text" class="input" placeholder="e.g. Site Admin" />
            </div>
            <div class="field">
              <label for="rec-notes">Notes (optional)</label>
              <input id="rec-notes" name="notes" type="text" class="input" placeholder="Short technical note" />
            </div>
            <button type="submit" class="btn btn-primary" style="width:100%;">Save Entry to SQLite</button>
          </form>
        </div>

        <div>
          <div class="toolbar">
            <div class="segmented" id="status-filter" role="tablist" aria-label="Filter entries">
              <button type="button" class="seg-btn active" data-filter="all">All</button>
              <button type="button" class="seg-btn" data-filter="active">Active</button>
              <button type="button" class="seg-btn" data-filter="completed">Completed</button>
            </div>
            <input id="record-search" type="search" class="input search-box" placeholder="Search title, category, or owner..." aria-label="Search entries" />
          </div>

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="width:54px;">ID</th>
                  <th>Entry</th>
                  <th>Category</th>
                  <th>Owner</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th class="num-col">Actions</th>
                </tr>
              </thead>
              <tbody id="records-tbody"></tbody>
            </table>
          </div>

          <div id="records-empty" class="empty-state" hidden>
            <p>No matching entries found in SQLite storage.</p>
            <button type="button" id="focus-create-btn" class="btn btn-sm btn-primary">Create First Entry</button>
          </div>
        </div>
      </div>
    </section>

    <section id="echo" class="section-card">
      <div class="section-head">
        <div>
          <h2 class="section-title">03. Live POST Request &amp; SHA-256 Server Echo</h2>
          <p class="section-subtitle">Submit any custom text payload to verify real server-side POST parsing, hashing, and timestamp generation.</p>
        </div>
      </div>
      <div class="echo-grid">
        <form id="echo-form">
          <div class="field">
            <label for="echo-message">Test Payload</label>
            <input id="echo-message" name="message" type="text" class="input" value="Public HTML multi-stack demo confirmed working" />
          </div>
          <button type="submit" class="btn btn-primary">Send POST Echo Request</button>
        </form>
        <div>
          <pre id="echo-output" class="output-box mono">Submit the form to inspect the live JSON response from app.py...</pre>
        </div>
      </div>
    </section>

    <footer class="footer">
      <span>Hosted in {_esc(proj_folder)} · Isolated SQLite &amp; Polyglot Runtime</span>
      <div style="display:flex;gap:16px;">
        <a href="/ws-admin/public-html">File Manager</a>
        <a href="/ws-admin/public-html?tab=runtime&amp;project=demo-live-suite">Runtime Inspector</a>
        <a href="/ws-admin/public-html?tab=settings">Domain Settings</a>
      </div>
    </footer>
  </main>

  <script>window.__DEMO_CONFIG__ = {cfg_json};</script>
  <script src="{_esc(js_src)}"></script>
</body>
</html>"""


def handle_request(ctx: dict[str, Any]) -> tuple[int, str, Any, dict[str, str]]:
    proj_dir = Path(ctx["project_dir"])
    subpath = str(ctx.get("subpath") or "/").rstrip("/") or "/"
    method = str(ctx.get("method") or "GET").upper()
    form = ctx.get("form") or {}
    query = ctx.get("query") or {}

    conn = _get_conn(proj_dir)
    try:
        if subpath == "/api/health":
            env_cfg = ctx.get("env") or {}
            cnt = conn.execute("SELECT COUNT(*) FROM demo_records").fetchone()[0]
            return 200, "application/json; charset=utf-8", {
                "ok": True,
                "project_folder": "public_html/demo-live-suite",
                "app_name": env_cfg.get("APP_NAME", "Public HTML Verification Workbench"),
                "app_env": env_cfg.get("APP_ENV", "production"),
                "python_version": platform.python_version(),
                "sqlite_version": sqlite3.sqlite_version,
                "record_count": cnt,
                "host": (ctx.get("headers") or {}).get("host", "localhost:3000"),
                "server_time": datetime.now(timezone.utc).isoformat(),
            }, {"Cache-Control": "no-store"}

        if subpath == "/api/tasks":
            if method == "GET":
                rows = conn.execute(
                    "SELECT id, title, category, owner, status, notes, created_at FROM demo_records ORDER BY id DESC"
                ).fetchall()
                return 200, "application/json; charset=utf-8", {
                    "ok": True,
                    "records": [dict(r) for r in rows],
                }, {"Cache-Control": "no-store"}

            if method == "POST":
                title = str(form.get("title", "")).strip()[:160]
                if not title:
                    return 400, "application/json; charset=utf-8", {"ok": False, "error": "Title is required."}, {}
                category = str(form.get("category", "Runtime")).strip()[:48] or "Runtime"
                owner = str(form.get("owner", "Operator")).strip()[:48] or "Operator"
                notes = str(form.get("notes", "")).strip()[:240]
                now_s = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                cur = conn.execute(
                    "INSERT INTO demo_records (title, category, owner, status, notes, created_at) VALUES (?, ?, ?, 'active', ?, ?)",
                    (title, category, owner, notes, now_s),
                )
                conn.commit()
                row = conn.execute(
                    "SELECT id, title, category, owner, status, notes, created_at FROM demo_records WHERE id = ?",
                    (cur.lastrowid,),
                ).fetchone()
                return 201, "application/json; charset=utf-8", {"ok": True, "record": dict(row)}, {}

        if subpath == "/api/tasks/toggle" and method == "POST":
            try:
                rec_id = int(form.get("id", 0))
            except Exception:
                rec_id = 0
            row = conn.execute("SELECT status FROM demo_records WHERE id = ?", (rec_id,)).fetchone()
            if not row:
                return 404, "application/json; charset=utf-8", {"ok": False, "error": "Record not found."}, {}
            new_st = "active" if row["status"] == "completed" else "completed"
            conn.execute("UPDATE demo_records SET status = ? WHERE id = ?", (new_st, rec_id))
            conn.commit()
            return 200, "application/json; charset=utf-8", {"ok": True, "id": rec_id, "status": new_st}, {}

        if subpath == "/api/tasks/delete" and method == "POST":
            try:
                rec_id = int(form.get("id", 0))
            except Exception:
                rec_id = 0
            cur = conn.execute("DELETE FROM demo_records WHERE id = ?", (rec_id,))
            conn.commit()
            if cur.rowcount == 0:
                return 404, "application/json; charset=utf-8", {"ok": False, "error": "Record not found."}, {}
            return 200, "application/json; charset=utf-8", {"ok": True, "deleted_id": rec_id}, {}

        if subpath == "/api/echo" and method == "POST":
            msg = str(form.get("message", "")).strip()[:500]
            digest = hashlib.sha256(msg.encode("utf-8")).hexdigest()
            words = [w for w in msg.split() if w]
            return 200, "application/json; charset=utf-8", {
                "ok": True,
                "echo": msg,
                "char_count": len(msg),
                "word_count": len(words),
                "sha256": digest,
                "processed_by": f"Python {platform.python_version()} inside public_html/demo-live-suite",
                "server_time_utc": datetime.now(timezone.utc).isoformat(),
            }, {"Cache-Control": "no-store"}

        if subpath in ("/", "/index.html"):
            body = _render_dashboard(ctx, conn)
            return 200, "text/html; charset=utf-8", body, {"Cache-Control": "no-cache"}

        return 404, "application/json; charset=utf-8", {"ok": False, "error": f"Unknown demo endpoint: {subpath}"}, {}
    finally:
        conn.close()
