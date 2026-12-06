"""
Workshop Universal Polyglot App Runtime & Backend Stack Engine (`ws_compat/public_html_runtime.py`).

Enables `public_html` to host, compile, execute, and manage software & web apps across
all major programming languages and backend technologies:
- Python (Workshop `handle_request`, PEP-3333 WSGI `application`/`app`, CGI/Script `.py`)
- Node.js & TypeScript / Bun (`.js`, `.mjs`, `.cjs`, `.ts`, `.tsx`, Express/Vite/Next/SPA)
- PHP & Laravel MVC (`php-cgi`/`php` CLI + built-in Python Laravel/Blade bridge)
- C & C++ (`gcc` / `g++` cached auto-compile + CGI execution)
- Perl (`.pl`), Bash/Shell (`.sh`), Ruby (`.rb`), Go (`.go`), Rust (`.rs`), Java (`.java`)
- Per-project `.env` manager, SQLite DB provisioner, safe dependency/build runner,
  and localhost reverse-proxy App Process Supervisor (Start / Stop / Restart / Logs).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import mimetypes
import os
import re
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

import ws_config
from ws_includes.db import get_option, update_option, wsdb
from ws_includes.formatting import esc_html, now_iso


DEFAULT_RUNTIME_SETTINGS: dict[str, Any] = {
    "polyglot_enabled": True,
    "execution_timeout": 12,
    "enable_api_cors": True,
    "cors_allow_origin": "*",
    "enabled_languages": {
        "python": True,
        "nodejs": True,
        "typescript_bun": True,
        "php": True,
        "laravel": True,
        "c_cpp": True,
        "perl": True,
        "bash": False,  # Disabled by default for safety; admin can toggle on
        "ruby": True,
        "go": True,
        "rust": True,
        "java": True,
        "proxy_apps": True,
    },
}

ALLOWED_PROCESS_BINARIES = {
    "python", "python3", "uvicorn", "gunicorn", "flask",
    "node", "npm", "npx", "bun", "bunx",
    "php", "ruby", "go", "perl", "java",
}

BLOCKED_SHELL_TOKENS = (";", "&&", "||", "|", "`", "$(", ">", "<", "\n", "\r")


def _pub_root() -> Path:
    d = (ws_config.BASE_DIR / "public_html").resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cache_root() -> Path:
    d = (ws_config.WS_CONTENT_DIR / "cache" / "public_html_runtime").resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _logs_root() -> Path:
    d = (_cache_root() / "logs").resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _bin_cache_root() -> Path:
    d = (_cache_root() / "bins").resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _is_within(target: Path, base: Path) -> bool:
    try:
        tr = target.resolve()
        br = base.resolve()
        return tr == br or str(tr).startswith(str(br) + os.sep)
    except Exception:
        return False


def _clean_rel(raw: str) -> tuple[bool, str]:
    s = str(raw or "").replace("\\", "/").strip().strip("/")
    if "\x00" in s:
        return False, ""
    parts = [p for p in s.split("/") if p and p != "."]
    if any(p == ".." for p in parts):
        return False, ""
    return True, "/".join(parts)


# ---------------------------------------------------------------------------
# Runtime Configuration & System Stack Discovery
# ---------------------------------------------------------------------------

def get_runtime_settings() -> dict[str, Any]:
    raw = get_option("ws_public_html_runtime_settings", {})
    cfg = {
        "polyglot_enabled": DEFAULT_RUNTIME_SETTINGS["polyglot_enabled"],
        "execution_timeout": DEFAULT_RUNTIME_SETTINGS["execution_timeout"],
        "enable_api_cors": DEFAULT_RUNTIME_SETTINGS["enable_api_cors"],
        "cors_allow_origin": DEFAULT_RUNTIME_SETTINGS["cors_allow_origin"],
        "enabled_languages": dict(DEFAULT_RUNTIME_SETTINGS["enabled_languages"]),
    }
    if isinstance(raw, dict):
        for k in ("polyglot_enabled", "execution_timeout", "enable_api_cors", "cors_allow_origin"):
            if k in raw:
                cfg[k] = raw[k]
        if isinstance(raw.get("enabled_languages"), dict):
            for lk, lv in raw["enabled_languages"].items():
                if lk in cfg["enabled_languages"]:
                    cfg["enabled_languages"][lk] = bool(lv)
    try:
        t = int(cfg["execution_timeout"])
        cfg["execution_timeout"] = max(2, min(t, 60))
    except Exception:
        cfg["execution_timeout"] = 12
    return cfg


def save_runtime_settings(form: dict[str, Any]) -> tuple[bool, str]:
    langs = {}
    for lk in DEFAULT_RUNTIME_SETTINGS["enabled_languages"]:
        langs[lk] = bool(form.get(f"lang_{lk}"))

    try:
        timeout_val = max(2, min(int(form.get("execution_timeout", 12)), 60))
    except Exception:
        timeout_val = 12

    cors_origin = str(form.get("cors_allow_origin", "*")).strip() or "*"
    cfg = {
        "polyglot_enabled": bool(form.get("polyglot_enabled")),
        "execution_timeout": timeout_val,
        "enable_api_cors": bool(form.get("enable_api_cors")),
        "cors_allow_origin": cors_origin,
        "enabled_languages": langs,
    }
    update_option("ws_public_html_runtime_settings", cfg)
    return True, "Backend language runtimes & execution policy updated."


def _probe_binary(names: list[str], ver_flag: str = "--version") -> dict[str, Any]:
    for name in names:
        path = shutil.which(name)
        if path:
            ver = "Installed"
            try:
                res = subprocess.run(
                    [path, ver_flag],
                    capture_output=True,
                    text=True,
                    timeout=3,
                )
                txt = (res.stdout or res.stderr or "").strip()
                if txt:
                    ver = txt.splitlines()[0][:80]
            except Exception:
                pass
            return {"available": True, "binary": name, "path": path, "version": ver}
    return {"available": False, "binary": names[0], "path": "", "version": "Not installed"}


def detect_available_runtimes() -> list[dict[str, Any]]:
    """Inspect all programming language runtimes & compilers available to public_html."""
    specs = [
        ("python", "Python (WSGI / Script / Flask / FastAPI)", ["python3", "python"], "--version", "Native + Subprocess"),
        ("nodejs", "Node.js & npm (Express / React / Vite / Next)", ["node"], "--version", "Native + Proxy"),
        ("npm", "npm Package Manager", ["npm"], "--version", "Package Builder"),
        ("typescript_bun", "Bun / TypeScript (.ts / .tsx / JSX)", ["bun"], "--version", "Native TS/JS"),
        ("php", "PHP / CGI Runtime", ["php-cgi", "php"], "--version", "CGI + Built-in Fallback"),
        ("laravel", "Laravel / Blade MVC Bridge", ["python3"], "--version", "Built-in Python Bridge"),
        ("c_cpp", "C & C++ Compiler (GCC / G++)", ["gcc", "g++"], "--version", "Auto-Compile + Run"),
        ("perl", "Perl CGI & Scripting", ["perl"], "-v", "Subprocess CGI"),
        ("bash", "Bash / Shell Scripts (.sh)", ["bash", "sh"], "--version", "Subprocess CGI"),
        ("go", "Go (Golang)", ["go"], "version", "go run / Binary"),
        ("ruby", "Ruby", ["ruby"], "--version", "Subprocess CGI"),
        ("rust", "Rust (rustc / cargo)", ["rustc", "cargo"], "--version", "Auto-Compile + Run"),
        ("java", "Java (JDK)", ["java", "javac"], "-version", "JVM Runner"),
        ("sqlite", "SQLite3 Storage Engine", ["python3"], "-c", "Built-in Python Engine"),
    ]
    out: list[dict[str, Any]] = []
    for key, label, bins, flag, mode in specs:
        if key == "sqlite":
            out.append({
                "key": key,
                "label": label,
                "available": True,
                "binary": "sqlite3",
                "path": "stdlib",
                "version": f"SQLite {sqlite3.sqlite_version}",
                "mode": mode,
            })
        elif key == "laravel":
            out.append({
                "key": key,
                "label": label,
                "available": True,
                "binary": "workshop-blade",
                "path": "ws_compat.framework_bridge",
                "version": "Blade + routes/web.php + routes/api.php",
                "mode": mode,
            })
        else:
            info = _probe_binary(bins, flag)
            info["key"] = key
            info["label"] = label
            info["mode"] = mode
            out.append(info)
    return out


# ---------------------------------------------------------------------------
# Per-Project Configuration, .env, SQLite DB & Stack Detection
# ---------------------------------------------------------------------------

def _get_projects_cfg() -> dict[str, dict[str, Any]]:
    raw = get_option("ws_public_html_projects_config", {})
    return raw if isinstance(raw, dict) else {}


def _save_projects_cfg(cfg: dict[str, dict[str, Any]]) -> None:
    update_option("ws_public_html_projects_config", cfg)


def get_project_config(project_rel: str) -> dict[str, Any]:
    ok, clean = _clean_rel(project_rel)
    if not ok:
        clean = ""
    all_cfg = _get_projects_cfg()
    item = all_cfg.get(clean, {})
    return {
        "project": clean,
        "stack": str(item.get("stack", "auto")),
        "entry_file": str(item.get("entry_file", "")),
        "start_cmd": str(item.get("start_cmd", "")),
        "proxy_port": int(item.get("proxy_port", 0) or 0),
        "pid": int(item.get("pid", 0) or 0),
        "env_injected": True,
        "db_file": str(item.get("db_file", "")),
        "auto_start": bool(item.get("auto_start", False)),
    }


def save_project_config(project_rel: str, updates: dict[str, Any]) -> tuple[bool, str]:
    ok, clean = _clean_rel(project_rel)
    if not ok or not clean:
        return False, "Select a valid project folder inside public_html."
    proj_dir = (_pub_root() / clean).resolve()
    if not _is_within(proj_dir, _pub_root()) or not proj_dir.is_dir():
        return False, "Project folder not found."

    all_cfg = _get_projects_cfg()
    cur = dict(all_cfg.get(clean, {}))
    for k in ("stack", "entry_file", "start_cmd", "proxy_port", "pid", "db_file", "auto_start"):
        if k in updates:
            cur[k] = updates[k]
    all_cfg[clean] = cur
    _save_projects_cfg(all_cfg)
    return True, f"Saved backend runtime configuration for 'public_html/{clean}'."


def detect_project_stack(proj_dir: Path) -> dict[str, Any]:
    """Auto-detect programming language, framework, package managers, and entrypoints."""
    has_pkg = (proj_dir / "package.json").is_file()
    has_req = (proj_dir / "requirements.txt").is_file()
    has_composer = (proj_dir / "composer.json").is_file()
    has_artisan = (proj_dir / "artisan").is_file() or (proj_dir / "routes" / "web.php").is_file()
    has_dist = any((proj_dir / d / "index.html").is_file() for d in ("dist", "build", "out", "public"))

    pkg_data: dict[str, Any] = {}
    if has_pkg:
        try:
            pkg_data = json.loads((proj_dir / "package.json").read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            pkg_data = {}

    deps = {}
    if isinstance(pkg_data.get("dependencies"), dict):
        deps.update(pkg_data["dependencies"])
    if isinstance(pkg_data.get("devDependencies"), dict):
        deps.update(pkg_data["devDependencies"])

    detected = "static"
    entry = ""
    suggested_start = ""

    if has_artisan:
        detected = "laravel"
        entry = "routes/web.php"
    elif (proj_dir / "wsgi.py").is_file() or (proj_dir / "app.py").is_file() or (proj_dir / "main.py").is_file():
        detected = "python"
        for cand in ("app.py", "main.py", "wsgi.py", "server.py"):
            if (proj_dir / cand).is_file():
                entry = cand
                break
        suggested_start = f"python3 {entry}" if entry else "python3 app.py"
    elif has_pkg:
        if any(k in deps for k in ("express", "fastify", "koa", "hono", "next", "nestjs")):
            detected = "nodejs"
        elif any(k in deps for k in ("react", "vue", "vite", "svelte", "astro")) and has_dist:
            detected = "nodejs-spa"
        else:
            detected = "nodejs"
        scripts = pkg_data.get("scripts", {}) if isinstance(pkg_data.get("scripts"), dict) else {}
        if "start" in scripts:
            suggested_start = "npm run start"
        elif (proj_dir / "server.js").is_file():
            entry = "server.js"
            suggested_start = "node server.js"
        elif (proj_dir / "index.js").is_file():
            entry = "index.js"
            suggested_start = "node index.js"
        elif (proj_dir / "index.ts").is_file():
            entry = "index.ts"
            suggested_start = "bun index.ts"
    elif (proj_dir / "index.ts").is_file() or (proj_dir / "app.ts").is_file():
        detected = "typescript_bun"
        entry = "index.ts" if (proj_dir / "index.ts").is_file() else "app.ts"
        suggested_start = f"bun {entry}"
    elif (proj_dir / "server.js").is_file() or (proj_dir / "app.js").is_file():
        detected = "nodejs"
        entry = "server.js" if (proj_dir / "server.js").is_file() else "app.js"
        suggested_start = f"node {entry}"
    elif (proj_dir / "index.php").is_file() or has_composer:
        detected = "php"
        entry = "index.php"
    elif (proj_dir / "main.go").is_file() or (proj_dir / "go.mod").is_file():
        detected = "go"
        entry = "main.go"
        suggested_start = "go run main.go"
    elif (proj_dir / "main.c").is_file() or (proj_dir / "main.cpp").is_file():
        detected = "c_cpp"
        entry = "main.c" if (proj_dir / "main.c").is_file() else "main.cpp"
    elif (proj_dir / "app.rb").is_file() or (proj_dir / "Gemfile").is_file():
        detected = "ruby"
        entry = "app.rb"
    elif (proj_dir / "index.html").is_file():
        detected = "static"
        entry = "index.html"

    return {
        "stack": detected,
        "entry": entry,
        "suggested_start": suggested_start,
        "has_package_json": has_pkg,
        "has_requirements_txt": has_req,
        "has_composer_json": has_composer,
        "has_dist": has_dist,
        "has_env": (proj_dir / ".env").is_file(),
        "has_db": (proj_dir / "app.db").is_file() or (proj_dir / "database.sqlite").is_file(),
    }


def read_project_env_text(project_rel: str) -> str:
    ok, clean = _clean_rel(project_rel)
    if not ok or not clean:
        return ""
    env_file = (_pub_root() / clean / ".env").resolve()
    if _is_within(env_file, _pub_root()) and env_file.is_file():
        return env_file.read_text(encoding="utf-8", errors="replace")
    return ""


def read_project_env_dict(proj_dir: Path) -> dict[str, str]:
    env_file = proj_dir / ".env"
    env: dict[str, str] = {}
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def save_project_env_text(project_rel: str, env_text: str) -> tuple[bool, str]:
    ok, clean = _clean_rel(project_rel)
    if not ok or not clean:
        return False, "Select a valid project folder."
    if "\x00" in env_text:
        return False, "Invalid characters in .env."
    proj_dir = (_pub_root() / clean).resolve()
    if not _is_within(proj_dir, _pub_root()) or not proj_dir.is_dir():
        return False, "Project folder not found."
    (proj_dir / ".env").write_text(env_text, encoding="utf-8")
    return True, f"Updated .env for 'public_html/{clean}'."


def provision_project_sqlite(project_rel: str, db_filename: str = "app.db") -> tuple[bool, str]:
    ok, clean = _clean_rel(project_rel)
    if not ok or not clean:
        return False, "Select a valid project folder."
    proj_dir = (_pub_root() / clean).resolve()
    if not _is_within(proj_dir, _pub_root()) or not proj_dir.is_dir():
        return False, "Project folder not found."

    safe_db = os.path.basename(db_filename or "app.db")
    if not re.fullmatch(r"[a-zA-Z0-9._-]+\.(db|sqlite|sqlite3)", safe_db):
        safe_db = "app.db"

    db_path = (proj_dir / safe_db).resolve()
    if not _is_within(db_path, proj_dir):
        return False, "Invalid database path."

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS app_items (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, payload TEXT, created_at TEXT)"
        )
        conn.commit()
    finally:
        conn.close()

    # Inject APP_DB_PATH and DATABASE_URL into project .env if not already present
    env_text = read_project_env_text(clean)
    lines = env_text.splitlines() if env_text else []
    keys_present = {l.split("=", 1)[0].strip() for l in lines if "=" in l and not l.strip().startswith("#")}
    if "APP_DB_PATH" not in keys_present:
        lines.append(f"APP_DB_PATH={db_path}")
    if "DATABASE_URL" not in keys_present:
        lines.append(f"DATABASE_URL=sqlite:///{db_path}")
    if "WORKSHOP_API_BASE" not in keys_present:
        lines.append("WORKSHOP_API_BASE=/ws-json/app/v1")
    (proj_dir / ".env").write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    save_project_config(clean, {"db_file": safe_db})
    return True, f"Provisioned SQLite database 'public_html/{clean}/{safe_db}' and wired .env."


# ---------------------------------------------------------------------------
# Safe Dependency Installer, Builder & Process Supervisor (PM2-Style)
# ---------------------------------------------------------------------------

def run_project_build_task(project_rel: str, task_kind: str) -> tuple[bool, str, str]:
    """Run safe package install or build task inside a project folder without shell=True."""
    ok, clean = _clean_rel(project_rel)
    if not ok or not clean:
        return False, "Select a valid project folder.", ""
    proj_dir = (_pub_root() / clean).resolve()
    if not _is_within(proj_dir, _pub_root()) or not proj_dir.is_dir():
        return False, "Project folder not found.", ""

    cmd: list[str] = []
    if task_kind == "npm_install":
        if not shutil.which("npm"):
            return False, "npm is not installed on this server.", ""
        if not (proj_dir / "package.json").is_file():
            return False, "package.json not found in this project.", ""
        cmd = ["npm", "install", "--no-audit", "--no-fund"]
    elif task_kind == "npm_build":
        if not shutil.which("npm"):
            return False, "npm is not installed on this server.", ""
        if not (proj_dir / "package.json").is_file():
            return False, "package.json not found in this project.", ""
        cmd = ["npm", "run", "build"]
    elif task_kind == "bun_install":
        if not shutil.which("bun"):
            return False, "Bun is not installed on this server.", ""
        cmd = ["bun", "install"]
    elif task_kind == "pip_install":
        if not (proj_dir / "requirements.txt").is_file():
            return False, "requirements.txt not found in this project.", ""
        target_site = (proj_dir / ".pylibs").resolve()
        target_site.mkdir(exist_ok=True)
        cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "--target", str(target_site), "-r", "requirements.txt"]
    elif task_kind == "composer_install":
        if not shutil.which("composer"):
            return False, "Composer is not installed on this server (Workshop built-in Laravel bridge does not require Composer).", ""
        cmd = ["composer", "install", "--no-interaction"]
    else:
        return False, "Unknown build task.", ""

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(proj_dir),
            capture_output=True,
            text=True,
            timeout=120,
        )
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        if proc.returncode == 0:
            return True, f"Task '{task_kind}' completed successfully.", output[-4000:]
        return False, f"Task '{task_kind}' exited with code {proc.returncode}.", output[-4000:]
    except Exception as exc:
        return False, f"Build task failed: {exc}", ""


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _allocate_free_port(clean_proj: str) -> int:
    all_cfg = _get_projects_cfg()
    used = {int(v.get("proxy_port", 0) or 0) for k, v in all_cfg.items() if k != clean_proj}
    existing = int(all_cfg.get(clean_proj, {}).get("proxy_port", 0) or 0)
    if 3101 <= existing <= 3999 and existing not in used:
        return existing
    for port in range(3101, 3999):
        if port not in used:
            return port
    return 3199


def _validate_start_cmd(raw_cmd: str) -> tuple[bool, list[str], str]:
    cmd_str = str(raw_cmd or "").strip()
    if not cmd_str:
        return False, [], "Please specify a start command (e.g. 'node server.js' or 'python3 app.py')."
    for tok in BLOCKED_SHELL_TOKENS:
        if tok in cmd_str:
            return False, [], f"Disallowed shell operator '{tok}' in start command."
    try:
        parts = shlex.split(cmd_str)
    except ValueError as exc:
        return False, [], f"Invalid command syntax: {exc}"
    if not parts:
        return False, [], "Empty start command."
    exe = os.path.basename(parts[0])
    if exe not in ALLOWED_PROCESS_BINARIES:
        return False, [], f"Executable '{exe}' is not in the allowed runtime list ({', '.join(sorted(ALLOWED_PROCESS_BINARIES))})."
    resolved = shutil.which(parts[0]) or shutil.which(exe)
    if not resolved:
        return False, [], f"Runtime binary '{exe}' is not installed on this server."
    parts[0] = resolved
    return True, parts, ""


def start_project_service(project_rel: str, start_cmd: str = "", port: int = 0, ensure_db: bool = True) -> tuple[bool, str]:
    cfg_rt = get_runtime_settings()
    if not cfg_rt.get("enabled_languages", {}).get("proxy_apps", True):
        return False, "Background proxy app services are disabled in Runtime Settings."

    ok, clean = _clean_rel(project_rel)
    if not ok or not clean:
        return False, "Invalid project folder."
    proj_dir = (_pub_root() / clean).resolve()
    if not _is_within(proj_dir, _pub_root()) or not proj_dir.is_dir():
        return False, "Project folder not found."

    p_cfg = get_project_config(clean)
    if p_cfg["pid"] and _is_pid_running(p_cfg["pid"]):
        stop_project_service(clean)

    chosen_cmd = start_cmd.strip() or p_cfg["start_cmd"] or detect_project_stack(proj_dir).get("suggested_start", "")
    ok_cmd, argv, err = _validate_start_cmd(chosen_cmd)
    if not ok_cmd:
        return False, err

    db_note = ""
    if ensure_db:
        try:
            from ws_includes.project_db import ensure_project_has_database
            ok_db, msg_db, _ = ensure_project_has_database(f"pub:{clean}")
            if ok_db and "Created SQLite database" in msg_db:
                db_note = " · Auto-created SQLite DB (app.db)"
        except Exception:
            pass

    chosen_port = port if (3100 <= port <= 3999) else _allocate_free_port(clean)
    env = dict(os.environ)
    env.update(read_project_env_dict(proj_dir))
    env["PORT"] = str(chosen_port)
    env["HOST"] = "127.0.0.1"
    env["WORKSHOP_PROJECT"] = clean
    if (proj_dir / ".pylibs").is_dir():
        prev_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{proj_dir / '.pylibs'}{os.pathsep}{prev_pp}" if prev_pp else str(proj_dir / ".pylibs")

    log_file = _logs_root() / f"{re.sub(r'[^a-zA-Z0-9_-]', '_', clean)}.log"
    try:
        lf = open(log_file, "ab")
        lf.write(f"\n[{now_iso()}] Starting: {' '.join(argv)} on 127.0.0.1:{chosen_port}\n".encode("utf-8"))
        lf.flush()
        proc = subprocess.Popen(
            argv,
            cwd=str(proj_dir),
            env=env,
            stdout=lf,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        time.sleep(0.35)
        if proc.poll() is not None:
            return False, f"Process exited immediately (code {proc.returncode}). Check service log for details."
        save_project_config(clean, {
            "start_cmd": chosen_cmd,
            "proxy_port": chosen_port,
            "pid": proc.pid,
            "stack": "proxy" if p_cfg.get("stack") == "auto" else p_cfg.get("stack", "auto"),
        })
        return True, f"Started '{clean}' service (PID {proc.pid}) on internal port {chosen_port}.{db_note}"
    except Exception as exc:
        return False, f"Could not start app service: {exc}"


def stop_project_service(project_rel: str) -> tuple[bool, str]:
    ok, clean = _clean_rel(project_rel)
    if not ok or not clean:
        return False, "Invalid project folder."
    p_cfg = get_project_config(clean)
    pid = p_cfg.get("pid", 0)
    if pid and _is_pid_running(pid):
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
        except Exception:
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception:
                pass
        time.sleep(0.2)
    save_project_config(clean, {"pid": 0})
    return True, f"Stopped service for 'public_html/{clean}'."


def read_project_service_log(project_rel: str, tail_bytes: int = 4096) -> str:
    ok, clean = _clean_rel(project_rel)
    if not ok or not clean:
        return ""
    log_file = _logs_root() / f"{re.sub(r'[^a-zA-Z0-9_-]', '_', clean)}.log"
    if not log_file.is_file():
        return ""
    data = log_file.read_bytes()
    return data[-tail_bytes:].decode("utf-8", errors="replace")


def list_managed_services() -> list[dict[str, Any]]:
    all_cfg = _get_projects_cfg()
    out: list[dict[str, Any]] = []
    for proj, item in sorted(all_cfg.items()):
        pid = int(item.get("pid", 0) or 0)
        running = _is_pid_running(pid)
        out.append({
            "project": proj,
            "stack": item.get("stack", "auto"),
            "start_cmd": item.get("start_cmd", ""),
            "port": int(item.get("proxy_port", 0) or 0),
            "pid": pid,
            "running": running,
        })
    return out


# ---------------------------------------------------------------------------
# Polyglot Request Execution Engine (Projects & Individual Language Files)
# ---------------------------------------------------------------------------

def _apply_cors_headers(headers: dict[str, str], cfg_rt: dict[str, Any]) -> dict[str, str]:
    out = dict(headers)
    if cfg_rt.get("enable_api_cors", True):
        out.setdefault("Access-Control-Allow-Origin", str(cfg_rt.get("cors_allow_origin", "*")))
        out.setdefault("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
        out.setdefault("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Workshop-Key")
    return out


def _build_cgi_env(
    target_or_dir: Path,
    proj_dir: Path,
    method: str,
    subpath: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
) -> tuple[dict[str, str], bytes]:
    env = dict(os.environ)
    env.update(read_project_env_dict(proj_dir))
    qs = "&".join(
        f"{quote(str(k))}={quote(str(v))}"
        for k, v in query.items()
        if not isinstance(v, list)
    )
    env.update({
        "GATEWAY_INTERFACE": "CGI/1.1",
        "REQUEST_METHOD": method.upper(),
        "SCRIPT_FILENAME": str(target_or_dir),
        "SCRIPT_NAME": "/" + target_or_dir.name,
        "PATH_INFO": subpath or "/",
        "QUERY_STRING": qs,
        "REDIRECT_STATUS": "200",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "WORKSHOP_PROJECT_DIR": str(proj_dir),
        "WORKSHOP_DB_PATH": str(ws_config.WS_CONTENT_DIR / "workshop.db"),
    })
    if "host" in req_headers:
        env["HTTP_HOST"] = req_headers["host"]
    if (proj_dir / ".pylibs").is_dir():
        prev_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{proj_dir / '.pylibs'}{os.pathsep}{prev_pp}" if prev_pp else str(proj_dir / ".pylibs")

    stdin_bytes = b""
    if method.upper() in ("POST", "PUT", "PATCH") and form:
        stdin_bytes = "&".join(
            f"{quote(str(k))}={quote(str(v))}" for k, v in form.items() if not isinstance(v, list)
        ).encode("utf-8")
        env["CONTENT_TYPE"] = "application/x-www-form-urlencoded"
        env["CONTENT_LENGTH"] = str(len(stdin_bytes))
    return env, stdin_bytes


def _parse_cgi_or_raw_output(
    raw_bytes: bytes,
    default_ctype: str = "text/html; charset=utf-8",
) -> tuple[int, str, bytes, dict[str, str]]:
    """Parse optional CGI Status/Content-Type headers, JSON auto-detection, or plain HTML."""
    for sep in (b"\r\n\r\n", b"\n\n"):
        if sep in raw_bytes[:2048]:
            head_b, body_b = raw_bytes.split(sep, 1)
            head_str = head_b.decode("latin-1", errors="replace")
            lines = head_str.splitlines()
            if lines and all(":" in l for l in lines) and any(
                l.lower().startswith(("content-type:", "status:", "location:")) for l in lines
            ):
                status = 200
                ctype = default_ctype
                extra: dict[str, str] = {}
                for hl in lines:
                    hk, hv = hl.split(":", 1)
                    h_low = hk.strip().lower()
                    if h_low == "status":
                        m = re.match(r"(\d{3})", hv.strip())
                        if m:
                            status = int(m.group(1))
                    elif h_low == "content-type":
                        ctype = hv.strip()
                    else:
                        extra[hk.strip()] = hv.strip()
                return status, ctype, body_b, extra

    stripped = raw_bytes.lstrip()
    if stripped.startswith((b"{", b"[")):
        try:
            json.loads(stripped.decode("utf-8"))
            return 200, "application/json; charset=utf-8", raw_bytes, {"Cache-Control": "no-cache"}
        except Exception:
            pass

    if stripped.startswith(b"<"):
        return 200, "text/html; charset=utf-8", raw_bytes, {"Cache-Control": "no-cache"}

    if default_ctype.startswith("text/plain"):
        return 200, default_ctype, raw_bytes, {"Cache-Control": "no-cache"}

    # Wrap console stdout cleanly in HTML if it's plain CLI output or return text/plain
    return 200, "text/plain; charset=utf-8", raw_bytes, {"Cache-Control": "no-cache"}


def _run_subprocess_script(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str],
    stdin_bytes: bytes,
    timeout: int,
    cfg_rt: dict[str, Any],
) -> tuple[int, str, bytes | str, dict[str, str]]:
    try:
        proc = subprocess.run(
            cmd,
            input=stdin_bytes,
            cwd=str(cwd),
            env=env,
            capture_output=True,
            timeout=timeout,
        )
        if proc.returncode != 0 and not proc.stdout:
            err_msg = (proc.stderr or b"Script execution failed.").decode("utf-8", errors="replace")
            return 500, "text/plain; charset=utf-8", err_msg, _apply_cors_headers({}, cfg_rt)
        st, ct, body, hdrs = _parse_cgi_or_raw_output(proc.stdout)
        return st, ct, body, _apply_cors_headers(hdrs, cfg_rt)
    except subprocess.TimeoutExpired:
        return 504, "text/plain; charset=utf-8", f"Execution timed out after {timeout}s.", {}
    except Exception as exc:
        return 500, "text/plain; charset=utf-8", f"Runtime error: {exc}", {}


def _compile_and_run_c_cpp(
    source_path: Path,
    is_cpp: bool,
    proj_dir: Path,
    method: str,
    subpath: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
    cfg_rt: dict[str, Any],
) -> tuple[int, str, bytes | str, dict[str, str]]:
    compiler = shutil.which("g++" if is_cpp else "gcc") or shutil.which("gcc")
    if not compiler:
        return 501, "text/plain; charset=utf-8", "GCC/G++ compiler is not installed on this server.", {}

    stat_res = source_path.stat()
    sig = hashlib.sha256(f"{source_path}:{stat_res.st_mtime_ns}:{stat_res.st_size}".encode()).hexdigest()[:20]
    bin_path = _bin_cache_root() / f"c_{sig}"
    if not bin_path.is_file():
        comp = subprocess.run(
            [compiler, "-O2", str(source_path), "-o", str(bin_path)],
            cwd=str(proj_dir),
            capture_output=True,
            text=True,
            timeout=20,
        )
        if comp.returncode != 0:
            return 500, "text/plain; charset=utf-8", f"Compile Error:\n{comp.stderr}", {}

    env, stdin_b = _build_cgi_env(source_path, proj_dir, method, subpath, query, form, req_headers)
    return _run_subprocess_script([str(bin_path)], proj_dir, env, stdin_b, int(cfg_rt["execution_timeout"]), cfg_rt)


def _execute_python_module_or_script(
    entry_path: Path,
    proj_dir: Path,
    method: str,
    subpath: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
    cfg_rt: dict[str, Any],
) -> tuple[int, str, bytes | str, dict[str, str]]:
    # 1. Check for native Python `handle_request(ctx)` or PEP-3333 WSGI `application` / `app`
    text_head = entry_path.read_text(encoding="utf-8", errors="ignore")[:262144]
    if "def handle_request(" in text_head or "def application(" in text_head:
        mod_hash = hashlib.md5(f"{entry_path}:{entry_path.stat().st_mtime_ns}".encode()).hexdigest()[:12]
        mod_name = f"ws_pub_py_{mod_hash}"
        spec = importlib.util.spec_from_file_location(mod_name, str(entry_path))
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            added_sys = False
            proj_str = str(proj_dir)
            if proj_str not in sys.path:
                sys.path.insert(0, proj_str)
                added_sys = True
            try:
                spec.loader.exec_module(mod)
                handler = getattr(mod, "handle_request", None)
                if callable(handler):
                    ctx = {
                        "method": method,
                        "subpath": subpath or "/",
                        "query": query,
                        "form": form,
                        "headers": req_headers,
                        "env": read_project_env_dict(proj_dir),
                        "project_dir": proj_dir,
                        "db": wsdb,
                        "get_option": get_option,
                    }
                    res = handler(ctx)
                    if isinstance(res, tuple) and len(res) >= 3:
                        st = int(res[0])
                        ct = str(res[1])
                        body = json.dumps(res[2]) if isinstance(res[2], (dict, list)) else res[2]
                        hdrs = res[3] if len(res) > 3 and isinstance(res[3], dict) else {}
                        return st, ct, body, _apply_cors_headers(hdrs, cfg_rt)
                    if isinstance(res, (dict, list)):
                        return 200, "application/json; charset=utf-8", json.dumps(res), _apply_cors_headers({}, cfg_rt)
                    return 200, "text/html; charset=utf-8", str(res), _apply_cors_headers({}, cfg_rt)

                wsgi_app = getattr(mod, "application", None) or getattr(mod, "app", None)
                if callable(wsgi_app) and not hasattr(wsgi_app, "wsgi_app"):
                    status_box: list[Any] = ["200 OK", []]

                    def _start_resp(st_line: str, resp_hdrs: list[tuple[str, str]], _exc: Any = None) -> None:
                        status_box[0] = st_line
                        status_box[1] = resp_hdrs

                    env, stdin_b = _build_cgi_env(entry_path, proj_dir, method, subpath, query, form, req_headers)
                    import io
                    env["wsgi.input"] = io.BytesIO(stdin_b)
                    env["wsgi.url_scheme"] = "http"
                    chunks = b"".join(
                        c if isinstance(c, bytes) else str(c).encode("utf-8")
                        for c in wsgi_app(env, _start_resp)
                    )
                    code = int(str(status_box[0]).split(" ", 1)[0])
                    ctype = "text/html; charset=utf-8"
                    hdr_dict: dict[str, str] = {}
                    for hk, hv in status_box[1]:
                        if hk.lower() == "content-type":
                            ctype = hv
                        else:
                            hdr_dict[hk] = hv
                    return code, ctype, chunks, _apply_cors_headers(hdr_dict, cfg_rt)
            finally:
                if added_sys and proj_str in sys.path:
                    sys.path.remove(proj_str)

    # 2. Subprocess execution (CGI / standard script)
    env, stdin_b = _build_cgi_env(entry_path, proj_dir, method, subpath, query, form, req_headers)
    return _run_subprocess_script([sys.executable, str(entry_path)], proj_dir, env, stdin_b, int(cfg_rt["execution_timeout"]), cfg_rt)


def execute_polyglot_file(
    target: Path,
    proj_dir: Path,
    method: str,
    subpath: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
) -> tuple[int, str, bytes | str, dict[str, str]] | None:
    """Execute a file by extension if polyglot execution is enabled for that language."""
    cfg_rt = get_runtime_settings()
    if not cfg_rt.get("polyglot_enabled", True):
        return None
    enabled = cfg_rt.get("enabled_languages", {})
    ext = target.suffix.lower()
    timeout = int(cfg_rt.get("execution_timeout", 12))

    # Avoid executing client-side browser JS bundles! Only run JS/TS as backend script when
    # explicitly named *.server.js / api/*.js / app.js / server.js or when inside a backend-configured folder,
    # OR let's be smart: frontend HTML pages load <script src="app.js"> expecting application/javascript!
    # VERY IMPORTANT: Never hijack browser frontend `<script src="script.js">` assets as server scripts!
    if ext in (".js", ".mjs", ".cjs"):
        # Only execute .js directly if query ?run=1 is passed OR it is a server/api entrypoint requested directly
        accept = req_headers.get("accept", "")
        is_browser_script_tag = req_headers.get("sec-fetch-dest", "") == "script" or (
            "application/javascript" in accept and "text/html" not in accept
        )
        if is_browser_script_tag:
            return None
        # Also only execute standalone .js if explicitly configured or named *.api.js / server.js / index.js without index.html
        if target.name.lower() not in ("server.js", "api.js", "handler.js") and not target.name.lower().endswith(".api.js") and query.get("run") != "1":
            return None
        if not enabled.get("nodejs", True):
            return None
        node_bin = shutil.which("node")
        if not node_bin:
            return None
        env, stdin_b = _build_cgi_env(target, proj_dir, method, subpath, query, form, req_headers)
        return _run_subprocess_script([node_bin, str(target)], proj_dir, env, stdin_b, timeout, cfg_rt)

    if ext in (".ts", ".tsx") and (
        target.name.lower() in ("index.ts", "app.ts", "server.ts", "api.ts") or query.get("run") == "1"
    ):
        if not enabled.get("typescript_bun", True):
            return None
        bun_bin = shutil.which("bun")
        if not bun_bin:
            return None
        env, stdin_b = _build_cgi_env(target, proj_dir, method, subpath, query, form, req_headers)
        return _run_subprocess_script([bun_bin, "run", str(target)], proj_dir, env, stdin_b, timeout, cfg_rt)

    if ext == ".py":
        if not enabled.get("python", True):
            return 403, "text/plain; charset=utf-8", "Python execution is disabled in Public html Runtime Settings.", {}
        return _execute_python_module_or_script(target, proj_dir, method, subpath, query, form, req_headers, cfg_rt)

    if ext in (".c", ".cpp"):
        if not enabled.get("c_cpp", True):
            return 403, "text/plain; charset=utf-8", "C/C++ execution is disabled in Public html Runtime Settings.", {}
        return _compile_and_run_c_cpp(target, ext == ".cpp", proj_dir, method, subpath, query, form, req_headers, cfg_rt)

    if ext == ".pl":
        if not enabled.get("perl", True):
            return 403, "text/plain; charset=utf-8", "Perl execution is disabled in Runtime Settings.", {}
        perl_bin = shutil.which("perl")
        if not perl_bin:
            return None
        env, stdin_b = _build_cgi_env(target, proj_dir, method, subpath, query, form, req_headers)
        return _run_subprocess_script([perl_bin, str(target)], proj_dir, env, stdin_b, timeout, cfg_rt)

    if ext == ".sh":
        if not enabled.get("bash", False):
            return 403, "text/plain; charset=utf-8", "Bash script execution is disabled by default. Enable it in Public html -> Backend & Runtimes.", {}
        bash_bin = shutil.which("bash") or shutil.which("sh")
        if not bash_bin:
            return None
        env, stdin_b = _build_cgi_env(target, proj_dir, method, subpath, query, form, req_headers)
        return _run_subprocess_script([bash_bin, str(target)], proj_dir, env, stdin_b, timeout, cfg_rt)

    if ext == ".rb":
        if not enabled.get("ruby", True):
            return None
        rb_bin = shutil.which("ruby")
        if not rb_bin:
            return None
        env, stdin_b = _build_cgi_env(target, proj_dir, method, subpath, query, form, req_headers)
        return _run_subprocess_script([rb_bin, str(target)], proj_dir, env, stdin_b, timeout, cfg_rt)

    if ext == ".go":
        if not enabled.get("go", True):
            return None
        go_bin = shutil.which("go")
        if not go_bin:
            return None
        env, stdin_b = _build_cgi_env(target, proj_dir, method, subpath, query, form, req_headers)
        return _run_subprocess_script([go_bin, "run", str(target)], proj_dir, env, stdin_b, max(timeout, 25), cfg_rt)

    return None


def _is_tcp_listening(host: str, port: int, timeout: float = 0.25) -> bool:
    if not (1 <= port <= 65535):
        return False
    import socket
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def ensure_autostart_public_html_services(wait_ready: bool = True) -> list[str]:
    """Start any configured auto_start public_html services (or mounted project_root app) on boot."""
    started: list[str] = []
    all_cfg = _get_projects_cfg()
    pub_cfg = get_option("ws_public_html_settings", {}) or {}
    default_proj = ""
    if isinstance(pub_cfg, dict) and pub_cfg.get("serving_mode") == "project_root":
        default_proj = str(pub_cfg.get("default_project") or "").strip()

    candidates: list[str] = []
    for proj_name, item in all_cfg.items():
        if isinstance(item, dict) and (item.get("auto_start") or (default_proj and proj_name == default_proj and item.get("start_cmd"))):
            candidates.append(proj_name)

    for proj_name in candidates:
        p_cfg = get_project_config(proj_name)
        port = int(p_cfg.get("proxy_port", 0) or 0)
        pid = int(p_cfg.get("pid", 0) or 0)
        if pid and _is_pid_running(pid) and (not port or _is_tcp_listening("127.0.0.1", port)):
            continue
        ok, msg = start_project_service(
            proj_name,
            start_cmd=p_cfg.get("start_cmd", ""),
            port=port if (3100 <= port <= 3999) else 0,
            ensure_db=False,
        )
        if ok:
            started.append(msg)
            if wait_ready:
                refreshed = get_project_config(proj_name)
                rport = int(refreshed.get("proxy_port", 0) or 0)
                if 3100 <= rport <= 3999:
                    deadline = time.time() + 8.0
                    while time.time() < deadline:
                        if _is_tcp_listening("127.0.0.1", rport):
                            break
                        time.sleep(0.2)
    return started


def stop_all_managed_services() -> None:
    all_cfg = _get_projects_cfg()
    for proj_name, item in list(all_cfg.items()):
        pid = int((item or {}).get("pid", 0) or 0)
        if pid and _is_pid_running(pid):
            try:
                stop_project_service(proj_name)
            except Exception:
                pass


def resolve_ws_proxy_target(
    path: str,
    query: dict[str, Any],
    req_headers: dict[str, str],
) -> tuple[str, int, str] | None:
    """Resolve (host, port, upstream_path) when a WebSocket upgrade targets a running public_html app."""
    from ws_admin.views_public_html import get_public_html_settings, match_domain_binding

    clean_path = "/" + str(path or "").lstrip("/")
    matched_vhost = match_domain_binding(req_headers, query)
    target_proj = ""
    upstream_subpath = clean_path

    if matched_vhost is not None and matched_vhost.get("project"):
        target_proj = str(matched_vhost.get("project") or "").strip()
    elif clean_path.startswith("/public_html/"):
        rest = clean_path[len("/public_html/"):]
        parts = [p for p in rest.split("/") if p]
        all_cfg = _get_projects_cfg()
        for cut in range(len(parts), 0, -1):
            cand = "/".join(parts[:cut])
            if cand in all_cfg:
                target_proj = cand
                upstream_subpath = "/" + "/".join(parts[cut:])
                break
    else:
        pub_cfg = get_public_html_settings()
        if pub_cfg.get("serving_mode") == "project_root" and pub_cfg.get("default_project"):
            target_proj = str(pub_cfg.get("default_project") or "").strip()
            mount = str(pub_cfg.get("mount_prefix") or "/")
            if mount != "/" and clean_path.startswith(mount):
                upstream_subpath = "/" + clean_path[len(mount):].lstrip("/")

    if not target_proj:
        return None
    p_cfg = get_project_config(target_proj)
    port = int(p_cfg.get("proxy_port", 0) or 0)
    pid = int(p_cfg.get("pid", 0) or 0)
    if 3100 <= port <= 3999 and ((pid and _is_pid_running(pid)) or _is_tcp_listening("127.0.0.1", port)):
        return ("127.0.0.1", port, upstream_subpath or "/")
    return None


def proxy_project_request(
    project_rel: str,
    subpath: str,
    method: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
    raw_body: bytes | None = None,
) -> tuple[int, str, bytes | str, dict[str, str]] | None:
    """If the project has a running managed service on localhost, reverse-proxy to it."""
    p_cfg = get_project_config(project_rel)
    port = int(p_cfg.get("proxy_port", 0) or 0)
    pid = int(p_cfg.get("pid", 0) or 0)
    running = (pid and _is_pid_running(pid)) or _is_tcp_listening("127.0.0.1", port)
    if not running and p_cfg.get("auto_start") and p_cfg.get("start_cmd"):
        ok_start, _ = start_project_service(
            project_rel,
            start_cmd=p_cfg.get("start_cmd", ""),
            port=port if (3100 <= port <= 3999) else 0,
            ensure_db=False,
        )
        if ok_start:
            p_cfg = get_project_config(project_rel)
            port = int(p_cfg.get("proxy_port", 0) or 0)
            deadline = time.time() + 6.0
            while time.time() < deadline:
                if _is_tcp_listening("127.0.0.1", port):
                    break
                time.sleep(0.2)
            running = _is_tcp_listening("127.0.0.1", port)
    if not (3100 <= port <= 3999) or not running:
        return None

    qs_parts = []
    for k, v in query.items():
        if k in ("ws_pub_host", "ws_domain", "ws_app_host", "ws_sub"):
            continue
        if isinstance(v, list):
            for item in v:
                qs_parts.append(f"{quote(str(k))}={quote(str(item))}")
        else:
            qs_parts.append(f"{quote(str(k))}={quote(str(v))}")
    qs = "&".join(qs_parts)
    clean_sub = "/" + subpath.lstrip("/")
    target_url = f"http://127.0.0.1:{port}{clean_sub}" + (f"?{qs}" if qs else "")
    body_bytes: bytes | None = None
    headers_out: dict[str, str] = {"X-Forwarded-Proto": "http"}
    if req_headers:
        for hk in (
            "accept",
            "accept-language",
            "authorization",
            "content-type",
            "cookie",
            "origin",
            "referer",
            "user-agent",
            "x-forwarded-host",
            "host",
        ):
            if req_headers.get(hk):
                headers_out[hk] = str(req_headers[hk])
    if raw_body is not None and method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
        body_bytes = raw_body
    elif method.upper() in ("POST", "PUT", "PATCH") and form:
        body_bytes = "&".join(f"{quote(str(k))}={quote(str(v))}" for k, v in form.items() if not isinstance(v, list)).encode("utf-8")
        headers_out["Content-Type"] = "application/x-www-form-urlencoded"

    req = urllib.request.Request(target_url, data=body_bytes, headers=headers_out, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            ctype = resp.headers.get("Content-Type", "text/html; charset=utf-8")
            resp_hdrs: dict[str, str] = {"Cache-Control": resp.headers.get("Cache-Control", "no-cache")}
            for rk in ("Set-Cookie", "ETag", "Last-Modified"):
                rv = resp.headers.get(rk)
                if rv:
                    resp_hdrs[rk] = rv
            return resp.status, ctype, resp.read(), resp_hdrs
    except urllib.error.HTTPError as he:
        return he.code, he.headers.get("Content-Type", "text/html; charset=utf-8"), he.read(), {}
    except Exception as exc:
        return 502, "text/plain; charset=utf-8", f"App Proxy 502 Bad Gateway: {exc}", {}


def dispatch_project_folder_runtime(
    proj_dir: Path,
    clean_proj: str,
    subpath: str,
    method: str,
    query: dict[str, Any],
    form: dict[str, Any],
    req_headers: dict[str, str],
    current_user: Optional[dict[str, Any]] = None,
    doc_root: str = "",
    raw_body: bytes | None = None,
) -> tuple[int, str, bytes | str, dict[str, str]] | None:
    """
    Dispatch HTTP requests targeting a project folder inside `public_html` when a
    polyglot runtime (proxy service, Laravel/PHP, Python app, Node/Bun backend, dist/) applies.
    Returns None if standard static/index handling should proceed.
    """
    cfg_rt = get_runtime_settings()
    if not cfg_rt.get("polyglot_enabled", True):
        return None
    enabled = cfg_rt.get("enabled_languages", {})

    # 1. Active Managed Background Proxy Service (Express, Next.js, FastAPI, Go, etc.)
    proxied = proxy_project_request(clean_proj, subpath, method, query, form, req_headers, raw_body=raw_body)
    if proxied is not None:
        return proxied

    p_cfg = get_project_config(clean_proj)
    stack = p_cfg.get("stack", "auto")
    if stack == "auto":
        stack = detect_project_stack(proj_dir)["stack"]

    ok_dr, clean_dr = _clean_rel(doc_root)
    if not ok_dr or clean_dr == ".":
        clean_dr = ""

    # 2. Laravel / PHP MVC Bridge
    if stack == "laravel" and enabled.get("laravel", True):
        from ws_compat.framework_bridge import _dispatch_laravel_app
        return _dispatch_laravel_app(proj_dir, clean_proj, clean_proj.replace("-", " ").title(), method, subpath, query, form, current_user, doc_root=clean_dr)

    # 3. Python Web App (app.py / main.py / wsgi.py) when no static asset or separate file takes precedence
    if stack == "python" and enabled.get("python", True):
        entry_name = p_cfg.get("entry_file") or next(
            (c for c in ("app.py", "main.py", "wsgi.py") if (proj_dir / c).is_file()), ""
        )
        clean_sub = subpath.lstrip("/")
        if clean_sub and clean_sub != entry_name:
            cand_file = (proj_dir / clean_sub).resolve()
            if _is_within(cand_file, proj_dir) and cand_file.is_file():
                # Let static assets and individual polyglot files (e.g. script.py, test.c) resolve directly
                return None

        if entry_name:
            entry_path = (proj_dir / entry_name).resolve()
            if _is_within(entry_path, proj_dir) and entry_path.is_file():
                return _execute_python_module_or_script(entry_path, proj_dir, method, subpath, query, form, req_headers, cfg_rt)

    # 4. Node/Vite/React compiled SPA (`doc_root`, `dist/`, `build/`, `out/`, `public/`)
    if stack in ("nodejs-spa", "nodejs") and (clean_dr or not (proj_dir / "index.html").is_file()):
        candidate_dirs = [clean_dr] if clean_dr else []
        for d in ("dist", "build", "out", "public"):
            if d not in candidate_dirs:
                candidate_dirs.append(d)
        for build_dir_name in candidate_dirs:
            bdir = (proj_dir / build_dir_name).resolve()
            if _is_within(bdir, proj_dir) and (bdir / "index.html").is_file():
                rel = subpath.lstrip("/") or "index.html"
                cand = (bdir / rel).resolve()
                if not _is_within(cand, bdir) or not cand.is_file():
                    cand = (bdir / "index.html").resolve()
                if cand.is_file():
                    ext = cand.suffix.lower()
                    ctype, _ = mimetypes.guess_type(str(cand))
                    if ext == ".css":
                        ctype = "text/css; charset=utf-8"
                    elif ext == ".js":
                        ctype = "application/javascript; charset=utf-8"
                    return 200, ctype or "text/html; charset=utf-8", cand.read_bytes(), {}

    return None
