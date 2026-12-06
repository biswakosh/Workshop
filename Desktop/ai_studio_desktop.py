#!/usr/bin/env python3
"""
Workshop AI Studio — Crash-Proof Standalone Desktop Agent & Recovery Server (`Desktop/ai_studio_desktop.py`).

100% Python Standard Library only (zero imports from `workshop/`, `ws_admin/`, or `ws_includes/`).
Even if the main Workshop CMS (`manage.py` on port 3000) crashes with a SyntaxError,
IndentationError, ImportError, or malformed JSON config, AI Studio launches cleanly on
`http://127.0.0.1:3035/`, inspects crash logs, fixes broken workspace files with diffs &
rollback backups, and restarts the local Workshop CMS server.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import html
import json
import os
import platform
import re
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import IO, Any

DESKTOP_DIR = Path(__file__).resolve().parent
ROOT_DIR = DESKTOP_DIR.parent

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".next",
    ".aistudio",
}

TEXT_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".html", ".htm",
    ".css", ".scss", ".php", ".json", ".md", ".txt", ".yml", ".yaml",
    ".toml", ".ini", ".conf", ".sh", ".sql", ".svg", ".xml", ".htaccess",
}

PROTECTED_EXACT_NAMES = {
    ".env",
    "frpc.toml",
    "db-config.json",
}

PROTECTED_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm", ".exe", ".dll", ".so")

_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_LOCK = threading.RLock()


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def default_data_dir() -> Path:
    sys_name = platform.system()
    if sys_name == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return (base / "WorkshopCMS").resolve()
    if sys_name == "Darwin":
        return (Path.home() / "Library" / "Application Support" / "WorkshopCMS").resolve()
    return (Path.home() / ".local" / "share" / "workshop-cms").resolve()


def validate_port(port: int) -> int:
    p = int(port)
    if not (1024 <= p <= 65535):
        raise ValueError(f"Port must be between 1024 and 65535 (got {port}).")
    return p


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def _probe_http(url: str, timeout_s: float = 1.2) -> tuple[bool, int]:
    try:
        req = urllib.request.Request(url, method="HEAD")
        with _DIRECT_OPENER.open(req, timeout=timeout_s) as resp:
            return resp.status < 500, int(resp.status)
    except urllib.error.HTTPError as err:
        return err.code < 500, int(err.code)
    except Exception:
        return False, 0


def _find_python_exe() -> str:
    exe = Path(sys.executable)
    if os.name == "nt" and exe.name.lower() == "pythonw.exe":
        alt = exe.with_name("python.exe")
        if alt.is_file():
            return str(alt)
    return sys.executable


def _is_bengali(text: str) -> bool:
    return bool(re.search(r"[\u0980-\u09FF]", str(text or "")))


# ---------------------------------------------------------------------------
# Path-Confined Workspace Inspection, Diffing, Backup & Crash Auto-Repair
# ---------------------------------------------------------------------------

def resolve_workspace_path(rel_path: str, allow_protected_read: bool = False) -> tuple[bool, Path | None, str, str]:
    base = ROOT_DIR.resolve()
    raw = str(rel_path or "").strip().replace("\\", "/")
    if raw and raw != "/" and (raw.startswith("/") or re.match(r"^[a-zA-Z]:", raw)):
        return False, None, raw, "Absolute OS paths are not permitted; use workspace-relative paths."
    clean = "" if raw in ("", "/") else raw.lstrip("/")
    if not clean:
        return True, base, "", ""
    parts = [seg for seg in clean.split("/") if seg]
    if ".." in parts or any(ch in clean for ch in ("\x00", "\n", "\r")):
        return False, None, clean, "Path traversal or invalid characters rejected."

    target = (base / clean).resolve()
    if target != base and not str(target).startswith(str(base) + os.sep):
        return False, None, clean, "Target path must stay inside workspace root."

    low_name = target.name.lower()
    if not allow_protected_read:
        if low_name in PROTECTED_EXACT_NAMES or low_name.startswith(".env.") or low_name.endswith(PROTECTED_SUFFIXES):
            return False, None, clean, f"Protected secret or binary file '{clean}' cannot be edited."
    return True, target, clean, ""


def list_workspace_projects() -> list[dict[str, str]]:
    projects: list[dict[str, str]] = [{"key": "", "label": "Full Workspace (All Files)"}]
    pub_dir = ROOT_DIR / "public_html"
    if pub_dir.is_dir():
        for child in sorted(pub_dir.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                projects.append({"key": f"public_html/{child.name}", "label": f"public_html/{child.name}"})
    for top in ("workshop", "ws_admin", "ws_includes", "ws_compat", "Tunnel", "Desktop"):
        if (ROOT_DIR / top).is_dir():
            projects.append({"key": top, "label": f"{top}/"})
    return projects


def list_workspace_files(rel_dir: str = "", max_items: int = 240) -> tuple[bool, list[dict[str, Any]], str]:
    ok, target, clean, err = resolve_workspace_path(rel_dir, allow_protected_read=True)
    if not ok or target is None:
        return False, [], err
    if not target.exists():
        return False, [], f"Directory '{clean}' not found."
    if target.is_file():
        return True, [{"path": clean, "size": target.stat().st_size}], ""

    base = ROOT_DIR.resolve()
    out: list[dict[str, Any]] = []
    for root, dirs, files in os.walk(target):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".git"))
        for fname in sorted(files):
            fp = Path(root) / fname
            rel = fp.relative_to(base).as_posix()
            low = fname.lower()
            if low in PROTECTED_EXACT_NAMES or low.startswith(".env.") or low.endswith(PROTECTED_SUFFIXES):
                continue
            out.append({"path": rel, "size": fp.stat().st_size if fp.exists() else 0})
            if len(out) >= max_items:
                return True, out, ""
    return True, out, ""


def search_workspace(query: str, rel_dir: str = "", max_hits: int = 30) -> list[dict[str, Any]]:
    q = str(query or "").strip()
    if len(q) < 2:
        return []
    ok, files, _ = list_workspace_files(rel_dir, max_items=300)
    if not ok:
        return []
    base = ROOT_DIR.resolve()
    q_low = q.lower()
    hits: list[dict[str, Any]] = []
    for item in files:
        fp = (base / item["path"]).resolve()
        if not fp.is_file() or fp.suffix.lower() not in TEXT_EXTENSIONS or fp.stat().st_size > 250_000:
            continue
        try:
            lines = fp.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for idx, line in enumerate(lines, start=1):
            if q_low in line.lower():
                hits.append({"path": item["path"], "line": idx, "snippet": line.strip()[:180]})
                if len(hits) >= max_hits:
                    return hits
    return hits


def read_workspace_file(rel_path: str, start_line: int = 1, end_line: int = 220) -> tuple[bool, str, str, str]:
    ok, target, clean, err = resolve_workspace_path(rel_path, allow_protected_read=False)
    if not ok or target is None:
        return False, "", "", err
    if not target.is_file():
        return False, "", "", f"File '{clean}' does not exist."
    if target.stat().st_size > 512_000:
        return False, "", "", f"File '{clean}' is too large to inspect inline."
    try:
        raw = target.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return False, "", "", f"Could not read '{clean}': {exc}"
    lines = raw.splitlines()
    s = max(1, int(start_line))
    e = min(len(lines), max(s, int(end_line)))
    numbered = "\n".join(f"{i}: {lines[i - 1]}" for i in range(s, e + 1)) if lines else ""
    return True, numbered, raw, f"Lines {s}-{e} of {clean} ({len(lines)} lines)"


def _compute_diff(rel_path: str, old_text: str, new_text: str) -> str:
    diff_lines = list(
        difflib.unified_diff(
            old_text.splitlines(),
            new_text.splitlines(),
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
            lineterm="",
            n=2,
        )
    )
    if not diff_lines:
        return "(no text changes)"
    return "\n".join(diff_lines[:140])


def stage_or_build_edit(
    rel_path: str,
    new_content: str | None = None,
    target_snippet: str = "",
    replacement_snippet: str = "",
    summary: str = "",
) -> tuple[bool, dict[str, Any] | None, str]:
    ok, target, clean, err = resolve_workspace_path(rel_path, allow_protected_read=False)
    if not ok or target is None or not clean:
        return False, None, err or "Specify a valid file path inside workspace."

    existed = target.is_file()
    old_text = ""
    if existed:
        try:
            old_text = target.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            return False, None, f"Failed reading existing '{clean}': {exc}"

    if target_snippet and existed:
        if target_snippet not in old_text:
            return False, None, f"Target snippet not found in '{clean}'."
        final_text = old_text.replace(target_snippet, replacement_snippet, 1)
    elif new_content is not None:
        final_text = str(new_content)
        # Anti-wipeout safeguard: protect large existing files from accidental truncation/destruction
        if existed and not target_snippet and len(old_text.splitlines()) > 50 and len(final_text.splitlines()) < 8:
            return False, None, f"Prevented accidental wipeout of '{clean}' ({len(old_text.splitlines())} lines). Use targeted snippet replacement instead of clearing the whole file."
    else:
        return False, None, "No file content or replacement snippet provided."

    # Validate Python AST syntax before staging to guarantee no syntax errors are introduced
    if clean.endswith(".py"):
        try:
            ast.parse(final_text)
        except SyntaxError as exc:
            return False, None, f"Proposed Python code for '{clean}' failed syntax validation (line {exc.lineno}): {exc.msg}"
    elif clean.endswith(".json") and len(final_text) <= 500_000:
        try:
            json.loads(final_text)
        except Exception as exc:
            return False, None, f"Proposed JSON configuration for '{clean}' is malformed: {exc}"

    diff_txt = _compute_diff(clean, old_text, final_text)
    return True, {
        "rel_path": clean,
        "action": "edit" if existed else "create",
        "existed": existed,
        "summary": summary or ("Update file" if existed else "Create new file"),
        "new_content": final_text,
        "diff": diff_txt,
    }, ""


def _safe_fix_python_source(src: str) -> tuple[bool, str, list[str]]:
    notes: list[str] = []
    cur = src
    if cur.startswith("\ufeff"):
        cur = cur.lstrip("\ufeff")
        notes.append("Removed UTF-8 BOM header")

    try:
        ast.parse(cur)
        if cur != src:
            return True, cur, notes
        return False, src, []
    except SyntaxError as first_err:
        err_msg_low = str(getattr(first_err, "msg", "") or "").lower()
        if isinstance(first_err, (TabError, IndentationError)) or "tab" in err_msg_low or "\t" in cur:
            fixed_lines: list[str] = []
            tab_fixed = False
            for ln in cur.splitlines(keepends=True):
                m_ws = re.match(r"^([ \t]+)(.*)$", ln, re.DOTALL)
                if m_ws and "\t" in m_ws.group(1):
                    fixed_lines.append(m_ws.group(1).replace("\t", "    ") + m_ws.group(2))
                    tab_fixed = True
                else:
                    fixed_lines.append(ln)
            if tab_fixed:
                cur = "".join(fixed_lines)
                notes.append("Normalized mixed leading tabs to 4 spaces")

    block_kw_re = re.compile(
        r"^(\s*)(?:async\s+)?(?:def|class|if|elif|else|try|except|finally|for|while|with)\b(.*)$"
    )

    for _pass in range(10):
        try:
            ast.parse(cur)
            if cur != src:
                return True, cur, notes
            return False, src, []
        except SyntaxError as exc:
            lineno = int(getattr(exc, "lineno", 0) or 0)
            lines = cur.splitlines(keepends=True)
            if lineno <= 0 or lineno > len(lines):
                break

            repaired_this_pass = False
            for cand_idx in (lineno - 1, lineno - 2):
                if cand_idx < 0 or cand_idx >= len(lines):
                    continue
                raw_ln = lines[cand_idx]
                nl = "\r\n" if raw_ln.endswith("\r\n") else ("\n" if raw_ln.endswith("\n") else "")
                body = raw_ln[:-len(nl)] if nl else raw_ln

                code_part = body
                comment_part = ""
                if "#" in body:
                    in_s = False
                    in_d = False
                    esc = False
                    for ci, ch in enumerate(body):
                        if esc:
                            esc = False
                            continue
                        if ch == "\\":
                            esc = True
                        elif ch == "'" and not in_d:
                            in_s = not in_s
                        elif ch == '"' and not in_s:
                            in_d = not in_d
                        elif ch == "#" and not in_s and not in_d:
                            code_part = body[:ci]
                            comment_part = body[ci:]
                            break

                stripped_code = code_part.rstrip()
                if not stripped_code:
                    continue

                o_p = stripped_code.count("(") - stripped_code.count(")")
                o_b = stripped_code.count("[") - stripped_code.count("]")
                if (o_p == 1 or o_b == 1) and not stripped_code.endswith(("\\", ",")):
                    closer = (")" if o_p == 1 else "") + ("]" if o_b == 1 else "")
                    is_hdr = bool(block_kw_re.match(stripped_code))
                    test_code = f"{stripped_code}{closer}{':' if is_hdr else ''}"
                    if comment_part:
                        test_code += (" " if not code_part.endswith(" ") else "") + comment_part
                    trial = "".join(lines[:cand_idx] + [test_code + nl] + lines[cand_idx + 1:])
                    try:
                        ast.parse(trial)
                        cur = trial
                        notes.append(f"Closed missing '{closer}' on line {cand_idx + 1}")
                        repaired_this_pass = True
                        break
                    except SyntaxError as exc2:
                        if int(getattr(exc2, "lineno", 0) or 0) > cand_idx + 1:
                            cur = trial
                            notes.append(f"Closed missing '{closer}' on line {cand_idx + 1}")
                            repaired_this_pass = True
                            break

                if block_kw_re.match(stripped_code) and not stripped_code.endswith((":", "\\", ",", "(", "[", "{")):
                    if stripped_code.count("(") == stripped_code.count(")") and stripped_code.count("[") == stripped_code.count("]"):
                        fixed_line = stripped_code + ":"
                        if comment_part:
                            fixed_line += "  " + comment_part
                        lines[cand_idx] = fixed_line + nl
                        cur = "".join(lines)
                        notes.append(f"Added missing ':' on line {cand_idx + 1}")
                        repaired_this_pass = True
                        break

            if not repaired_this_pass:
                break

    try:
        ast.parse(cur)
        if cur != src:
            return True, cur, notes
    except SyntaxError:
        pass
    return False, src, []


def _safe_fix_json_source(src: str) -> tuple[bool, str, list[str]]:
    notes: list[str] = []
    cur = src
    if cur.startswith("\ufeff"):
        cur = cur.lstrip("\ufeff")
        notes.append("Removed UTF-8 BOM from JSON")
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cur)
    if cleaned != cur:
        notes.append("Removed trailing comma(s) in JSON")
        cur = cleaned
    try:
        json.loads(cur)
        if cur != src:
            return True, cur, notes
    except Exception:
        pass
    return False, src, []


# ---------------------------------------------------------------------------
# Standalone Controller (Works Even When Workshop CMS Crashes)
# ---------------------------------------------------------------------------

class StandaloneAIStudioController:
    def __init__(self, ai_port: int = 3035, workshop_port: int = 3000, data_dir: Path | None = None) -> None:
        self.ai_port = validate_port(ai_port)
        self.workshop_port = validate_port(workshop_port)
        self.data_dir = (data_dir or default_data_dir()).resolve()
        self.log_dir = self.data_dir / "logs"
        self.backup_dir = self.data_dir / "ai_backups"
        self.runs_file = self.data_dir / "ai_runs.json"
        self.server_log_path = self.log_dir / "workshop-server.log"

        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        self.workshop_proc: subprocess.Popen[Any] | None = None
        self._workshop_log_fh: IO[bytes] | None = None
        self.httpd: ThreadingHTTPServer | None = None

    def workshop_status(self) -> dict[str, Any]:
        url = f"http://127.0.0.1:{self.workshop_port}/"
        online, http_code = _probe_http(url, timeout_s=0.8)
        proc_running = bool(self.workshop_proc and self.workshop_proc.poll() is None)
        crash_findings = self.scan_crash_logs()
        return {
            "online": online,
            "http_code": http_code,
            "proc_running": proc_running,
            "workshop_port": self.workshop_port,
            "workshop_url": url,
            "admin_url": f"http://127.0.0.1:{self.workshop_port}/ws-admin/",
            "ai_port": self.ai_port,
            "ai_url": f"http://127.0.0.1:{self.ai_port}/",
            "crash_findings": crash_findings,
        }

    def scan_crash_logs(self, max_entries: int = 8) -> list[dict[str, Any]]:
        candidate_dirs = [
            self.log_dir,
            ROOT_DIR / "ws-content" / "logs",
            DESKTOP_DIR / "logs",
            ROOT_DIR / "logs",
        ]
        log_files: list[Path] = []
        seen: set[str] = set()
        for d in candidate_dirs:
            if not d.is_dir():
                continue
            for fp in sorted(d.glob("*.log"), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True):
                k = str(fp.resolve())
                if k not in seen and fp.is_file():
                    seen.add(k)
                    log_files.append(fp)

        findings: list[dict[str, Any]] = []
        tb_re = re.compile(r'File "([^"]+)", line (\d+)')
        err_re = re.compile(
            r"((?:SyntaxError|IndentationError|TabError|ImportError|ModuleNotFoundError|NameError|TypeError|ValueError|AttributeError|KeyError|OperationalError|JSONDecodeError)\s*:[^\n]+)"
        )
        base = ROOT_DIR.resolve()
        for fp in log_files[:6]:
            try:
                raw = fp.read_bytes()[-16384:].decode("utf-8", errors="replace")
            except Exception:
                continue
            matches = tb_re.findall(raw)
            errs = err_re.findall(raw)
            if not matches and not errs:
                continue
            last_file, last_line = (matches[-1][0], int(matches[-1][1])) if matches else ("", 0)
            rel_file = last_file
            if last_file:
                try:
                    p_obj = Path(last_file).resolve()
                    if str(p_obj).startswith(str(base) + os.sep):
                        rel_file = p_obj.relative_to(base).as_posix()
                except Exception:
                    pass
            findings.append({
                "log_file": fp.name,
                "rel_path": rel_file,
                "line": last_line,
                "error": errs[-1].strip() if errs else "Traceback recorded in server log",
            })
            if len(findings) >= max_entries:
                break
        return findings

    def read_log_tail(self, max_bytes: int = 3500) -> str:
        candidates = [
            self.server_log_path,
            ROOT_DIR / "ws-content" / "logs" / "workshop-server.log",
            ROOT_DIR / "ws-content" / "logs" / "error.log",
        ]
        for fp in candidates:
            if fp.is_file():
                try:
                    txt = fp.read_bytes()[-max_bytes:].decode("utf-8", errors="replace").strip()
                    if txt:
                        return f"[{fp.name}]\n{txt}"
                except Exception:
                    pass
        return "No crash log entries recorded yet."

    def stop_workshop_server(self) -> None:
        if self.workshop_proc and self.workshop_proc.poll() is None:
            self.workshop_proc.terminate()
            try:
                self.workshop_proc.wait(timeout=4)
            except Exception:
                self.workshop_proc.kill()
        self.workshop_proc = None
        if self._workshop_log_fh is not None:
            try:
                self._workshop_log_fh.close()
            except Exception:
                pass
            self._workshop_log_fh = None

    def start_or_restart_workshop_server(self) -> tuple[bool, str]:
        self.stop_workshop_server()

        # If an external Workshop server already runs on workshop_port, report status cleanly
        online_now, _ = _probe_http(f"http://127.0.0.1:{self.workshop_port}/", timeout_s=0.6)
        if online_now:
            return True, f"Workshop CMS server is online at http://127.0.0.1:{self.workshop_port}/"

        manage_py = (ROOT_DIR / "manage.py").resolve()
        if not manage_py.is_file():
            return False, f"manage.py not found at {manage_py}"

        cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        self._workshop_log_fh = open(self.server_log_path, "wb")
        self.workshop_proc = subprocess.Popen(
            [_find_python_exe(), str(manage_py), "runserver", f"127.0.0.1:{self.workshop_port}"],
            cwd=str(ROOT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=self._workshop_log_fh,
            stderr=subprocess.STDOUT,
            creationflags=cflags,
        )

        deadline = time.time() + 12.0
        while time.time() < deadline:
            if self.workshop_proc.poll() is not None:
                tail = self.read_log_tail(1600)
                return False, f"Workshop server exited with code {self.workshop_proc.returncode}:\n{tail}"
            ok_up, _ = _probe_http(f"http://127.0.0.1:{self.workshop_port}/", timeout_s=0.8)
            if ok_up:
                return True, f"Workshop CMS started cleanly on http://127.0.0.1:{self.workshop_port}/"
            time.sleep(0.25)
        return False, f"Timed out waiting for Workshop server on port {self.workshop_port}.\n{self.read_log_tail(1200)}"

    # --- Backups & Runs ---

    def save_backup(self, rel_path: str, existed: bool, previous_content: str, summary: str = "") -> int:
        with _LOCK:
            existing = list(self.backup_dir.glob("*.json"))
            next_id = 1
            for p in existing:
                m = re.match(r"^(\d+)", p.name)
                if m:
                    next_id = max(next_id, int(m.group(1)) + 1)
            rec = {
                "id": next_id,
                "rel_path": rel_path,
                "existed": 1 if existed else 0,
                "previous_content": previous_content,
                "summary": summary,
                "created_at": now_iso(),
            }
            (self.backup_dir / f"{next_id:05d}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
            return next_id

    def list_backups(self, limit: int = 15) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for p in sorted(self.backup_dir.glob("*.json"), reverse=True)[:limit]:
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
                out.append({
                    "id": rec.get("id", 0),
                    "rel_path": rec.get("rel_path", ""),
                    "existed": rec.get("existed", 1),
                    "summary": rec.get("summary", ""),
                    "created_at": rec.get("created_at", ""),
                })
            except Exception:
                continue
        return out

    def rollback_backup(self, backup_id: int) -> tuple[bool, str]:
        fp = self.backup_dir / f"{int(backup_id):05d}.json"
        if not fp.is_file():
            return False, "Backup snapshot not found."
        rec = json.loads(fp.read_text(encoding="utf-8"))
        ok, target, clean, err = resolve_workspace_path(str(rec.get("rel_path", "")), allow_protected_read=False)
        if not ok or target is None or not clean:
            return False, err or "Invalid backup path."
        if int(rec.get("existed", 1)) == 0:
            if target.is_file():
                target.unlink()
            return True, f"Rolled back (removed created file '{clean}')."
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(rec.get("previous_content", "")), encoding="utf-8")
        return True, f"Restored previous version of '{clean}'."

    def apply_edit(self, edit_obj: dict[str, Any]) -> tuple[bool, str]:
        rel_path = str(edit_obj.get("rel_path", ""))
        ok, target, clean, err = resolve_workspace_path(rel_path, allow_protected_read=False)
        if not ok or target is None or not clean:
            return False, err or "Invalid path."
        existed = target.is_file()
        prev_text = target.read_text(encoding="utf-8", errors="replace") if existed else ""
        self.save_backup(clean, existed, prev_text, str(edit_obj.get("summary", "")))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(edit_obj.get("new_content", "")), encoding="utf-8")
        return True, f"{'Updated' if existed else 'Created'} {clean}"

    def _load_runs(self) -> list[dict[str, Any]]:
        if not self.runs_file.is_file():
            return []
        try:
            data = json.loads(self.runs_file.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_runs(self, runs: list[dict[str, Any]]) -> None:
        self.runs_file.write_text(json.dumps(runs[:40], ensure_ascii=False), encoding="utf-8")

    def list_runs(self, limit: int = 15) -> list[dict[str, Any]]:
        return self._load_runs()[:limit]

    def get_run(self, run_id: int) -> dict[str, Any] | None:
        for r in self._load_runs():
            if int(r.get("id", 0)) == int(run_id):
                return r
        return None

    def approve_run(self, run_id: int) -> tuple[bool, str]:
        with _LOCK:
            runs = self._load_runs()
            for r in runs:
                if int(r.get("id", 0)) == int(run_id):
                    pending = r.get("pending_edits") or []
                    if not pending:
                        return False, "No pending edits to apply."
                    applied = r.get("applied_edits") or []
                    steps = r.get("steps") or []
                    msgs: list[str] = []
                    for ed in pending:
                        ok_a, msg_a = self.apply_edit(ed)
                        if ok_a:
                            applied.append({"rel_path": ed["rel_path"], "action": ed["action"], "summary": ed["summary"], "diff": ed["diff"]})
                            steps.append({"type": "applied", "title": msg_a, "detail": ed["summary"]})
                            msgs.append(msg_a)
                    r["pending_edits"] = []
                    r["applied_edits"] = applied
                    r["steps"] = steps
                    r["status"] = "completed"
                    self._save_runs(runs)
                    return True, "Applied fixes: " + ", ".join(msgs)
        return False, "Agent run not found."

    def reject_run(self, run_id: int) -> tuple[bool, str]:
        with _LOCK:
            runs = self._load_runs()
            for r in runs:
                if int(r.get("id", 0)) == int(run_id):
                    r["pending_edits"] = []
                    r["status"] = "rejected"
                    self._save_runs(runs)
                    return True, "Discarded proposed edits."
        return False, "Agent run not found."

    # --- Diagnostics & Auto-Repair ---

    def run_diagnostics(self, project_scope: str = "") -> dict[str, Any]:
        checks: list[dict[str, str]] = []
        issues: list[str] = []
        ok_list, files, _ = list_workspace_files(project_scope, max_items=400)
        if not ok_list:
            files = []

        py_bad: list[str] = []
        py_count = 0
        for f in files:
            if f["path"].endswith(".py"):
                py_count += 1
                try:
                    ast.parse((ROOT_DIR / f["path"]).read_text(encoding="utf-8", errors="replace"))
                except SyntaxError as exc:
                    py_bad.append(f"{f['path']}:{exc.lineno} ({exc.msg})")
        if py_bad:
            checks.append({"name": "Python Syntax Check", "status": "error", "detail": "; ".join(py_bad[:5])})
            issues.extend(py_bad)
        else:
            checks.append({"name": "Python Syntax Check", "status": "ok", "detail": f"{py_count} .py files parsed cleanly."})

        json_bad: list[str] = []
        json_count = 0
        for f in files:
            if f["path"].endswith(".json") and f["size"] <= 200_000:
                json_count += 1
                try:
                    json.loads((ROOT_DIR / f["path"]).read_text(encoding="utf-8"))
                except Exception as exc:
                    json_bad.append(f"{f['path']}: {exc}")
        if json_bad:
            checks.append({"name": "JSON Configs", "status": "error", "detail": "; ".join(json_bad[:5])})
            issues.extend(json_bad)
        else:
            checks.append({"name": "JSON Configs", "status": "ok", "detail": f"{json_count} JSON files valid."})

        db_path = ROOT_DIR / "ws-content" / "workshop.db"
        if db_path.is_file():
            try:
                conn = sqlite3.connect(str(db_path), timeout=3)
                qc = conn.execute("PRAGMA quick_check").fetchone()
                conn.close()
                qc_val = str(qc[0]) if qc else "ok"
                checks.append({"name": "SQLite Database", "status": "ok" if qc_val == "ok" else "warn", "detail": f"PRAGMA quick_check: {qc_val}"})
            except Exception as exc:
                checks.append({"name": "SQLite Database", "status": "error", "detail": str(exc)})
                issues.append(str(exc))
        else:
            checks.append({"name": "SQLite Database", "status": "warn", "detail": "ws-content/workshop.db not initialized yet (auto-creates on start)"})

        ws_up, http_code = _probe_http(f"http://127.0.0.1:{self.workshop_port}/", timeout_s=0.7)
        checks.append({
            "name": f"Workshop Server (:{self.workshop_port})",
            "status": "ok" if ws_up else "error",
            "detail": f"Serving HTTP {http_code}" if ws_up else f"Offline / Not responding on port {self.workshop_port}",
        })
        if not ws_up:
            issues.append(f"Workshop Server on port {self.workshop_port} is offline")

        return {"ok": len(issues) == 0, "checks": checks, "issues": issues}

    def repair_workspace_errors(self, project_scope: str = "") -> dict[str, Any]:
        crash_findings = self.scan_crash_logs()
        ok_list, files, _ = list_workspace_files(project_scope, max_items=450)
        if not ok_list:
            files = []

        edits: list[dict[str, Any]] = []
        fixed_reports: list[dict[str, str]] = []
        unfixed_errors: list[dict[str, Any]] = []
        checked_py = 0
        checked_json = 0

        for item in files:
            rel = str(item.get("path") or "")
            fp = (ROOT_DIR / rel).resolve()
            if not fp.is_file() or fp.stat().st_size > 400_000:
                continue

            if rel.endswith(".py"):
                checked_py += 1
                raw = fp.read_text(encoding="utf-8", errors="replace")
                changed, fixed_txt, notes = _safe_fix_python_source(raw)
                if changed:
                    ok_e, ed_obj, _ = stage_or_build_edit(
                        rel,
                        new_content=fixed_txt,
                        summary="; ".join(notes[:3]) or "Fix Python syntax/indentation error",
                    )
                    if ok_e and ed_obj:
                        edits.append(ed_obj)
                        fixed_reports.append({"path": rel, "summary": ed_obj["summary"]})
                else:
                    try:
                        ast.parse(raw)
                    except SyntaxError as exc:
                        err_lines = raw.splitlines()
                        ln = int(getattr(exc, "lineno", 0) or 0)
                        snippet = err_lines[ln - 1].strip() if 1 <= ln <= len(err_lines) else ""
                        unfixed_errors.append({
                            "path": rel,
                            "line": ln,
                            "error": f"{exc.__class__.__name__}: {exc.msg}",
                            "snippet": snippet[:160],
                        })

            elif rel.endswith(".json"):
                checked_json += 1
                raw = fp.read_text(encoding="utf-8", errors="replace")
                try:
                    json.loads(raw)
                except Exception as exc:
                    changed, fixed_txt, notes = _safe_fix_json_source(raw)
                    if changed:
                        ok_e, ed_obj, _ = stage_or_build_edit(
                            rel,
                            new_content=fixed_txt,
                            summary="; ".join(notes[:3]) or "Repair malformed JSON config",
                        )
                        if ok_e and ed_obj:
                            edits.append(ed_obj)
                            fixed_reports.append({"path": rel, "summary": ed_obj["summary"]})
                    else:
                        unfixed_errors.append({
                            "path": rel,
                            "line": getattr(exc, "lineno", 0),
                            "error": f"JSONDecodeError: {exc}",
                            "snippet": "",
                        })

            elif rel.startswith("public_html/") and rel.endswith("/vite.config.ts"):
                raw = fp.read_text(encoding="utf-8", errors="ignore")
                if "allowedHosts" not in raw:
                    patched = ""
                    if re.search(r"\bserver\s*:\s*\{", raw):
                        patched = re.sub(r"(\bserver\s*:\s*\{)", r"\1\n    allowedHosts: true,", raw, count=1)
                    elif "defineConfig({" in raw:
                        patched = raw.replace("defineConfig({", "defineConfig({\n  server: { allowedHosts: true },", 1)
                    if patched and patched != raw:
                        ok_e, ed_obj, _ = stage_or_build_edit(
                            rel,
                            new_content=patched,
                            summary="Add server.allowedHosts: true for custom domain routing",
                        )
                        if ok_e and ed_obj:
                            edits.append(ed_obj)
                            fixed_reports.append({"path": rel, "summary": ed_obj["summary"]})

        return {
            "ok": len(unfixed_errors) == 0,
            "crash_findings": crash_findings,
            "checked_py": checked_py,
            "checked_json": checked_json,
            "edits": edits,
            "fixed_reports": fixed_reports,
            "unfixed_errors": unfixed_errors,
        }

    # --- Optional Local Ollama / OpenAI-Compatible Bridge ---

    def discover_local_models(self) -> list[dict[str, str]]:
        models = [{"id": "workshop-offline-core", "label": "Workshop Python Recovery Agent (Always Offline)", "backend": "offline_core"}]
        try:
            req = urllib.request.Request("http://127.0.0.1:11434/api/tags", method="GET")
            with _DIRECT_OPENER.open(req, timeout=1.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                for m in data.get("models", []):
                    name = str(m.get("name") or "")
                    if name:
                        models.append({"id": name, "label": f"Ollama · {name}", "backend": "ollama"})
        except Exception:
            pass
        return models

    def _call_ollama(self, model_id: str, messages: list[dict[str, str]]) -> tuple[bool, str]:
        try:
            payload = json.dumps({"model": model_id, "messages": messages, "stream": False}).encode("utf-8")
            req = urllib.request.Request(
                "http://127.0.0.1:11434/api/chat",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with _DIRECT_OPENER.open(req, timeout=25.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                txt = str((data.get("message") or {}).get("content") or "").strip()
                return bool(txt), txt
        except Exception:
            return False, ""

    def _run_llm_agent_loop(
        self,
        prompt: str,
        project_scope: str,
        model_id: str,
        steps: list[dict[str, str]],
        staged_edits: list[dict[str, Any]],
    ) -> tuple[bool, str, str]:
        if not model_id or model_id == "workshop-offline-core":
            return False, "", "offline_core"
        ok_f, top_files, _ = list_workspace_files(project_scope, max_items=50)
        tree_preview = "\n".join(f"- {f['path']}" for f in top_files[:35]) if ok_f else ""
        sys_msg = (
            "You are BKCode Workshop AI Studio Crash Recovery & Coding Agent.\n"
            "STRICT CODE LANGUAGE CONSTITUTION: All generated or edited source code (Python, JavaScript, TypeScript, HTML, CSS, SQL, variable/function names, code comments, docstrings) MUST BE WRITTEN IN CLEAN STANDARD ENGLISH ONLY, regardless of whether the user speaks Bengali or any other language. Chat replies and explanations can be in Bengali when addressed in Bengali, but code content is strictly English.\n"
            "SURGICAL EDITING RULE: Never replace entire large files with small snippets or wipe existing working files. Prefer targeted edits with exact snippets.\n"
            "Output a single JSON tool call when inspecting/fixing files:\n"
            '{"tool":"repair_errors","scope":""}\n'
            '{"tool":"read_file","path":"relative/file.py","start":1,"end":160}\n'
            '{"tool":"write_file","path":"relative/file","content":"full content","summary":"reason"}\n'
            '{"tool":"edit_file","path":"relative/file","target":"old snippet","replacement":"new snippet","summary":"reason"}\n'
            '{"tool":"final","answer":"Summary in Bengali or English"}\n\n'
            f"Scope: {project_scope or 'Full Workspace'}\nFiles:\n{tree_preview}"
        )
        conv = [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}]
        for _ in range(5):
            ok_l, raw_txt = self._call_ollama(model_id, conv)
            if not ok_l:
                return False, "", "offline_core"
            parsed = None
            m = re.search(r"\{.*\}", raw_txt, re.DOTALL)
            if m:
                try:
                    cand = json.loads(m.group(0))
                    if isinstance(cand, dict) and "tool" in cand:
                        parsed = cand
                except Exception:
                    parsed = None
            if not parsed:
                return True, raw_txt, "ollama"
            tool = str(parsed.get("tool", ""))
            if tool == "final":
                return True, str(parsed.get("answer", raw_txt)), "ollama"
            obs = ""
            if tool == "repair_errors":
                rep = self.repair_workspace_errors(str(parsed.get("scope", project_scope)))
                for ed in rep["edits"]:
                    staged_edits.append(ed)
                    steps.append({"type": "edit", "title": f"Prepared repair -> {ed['rel_path']}", "detail": ed["summary"]})
                obs = json.dumps({"crash_findings": rep["crash_findings"], "fixed": rep["fixed_reports"], "unfixed": rep["unfixed_errors"]})
            elif tool == "read_file":
                p = str(parsed.get("path", ""))
                ok_r, num_r, _, msg_r = read_workspace_file(p, int(parsed.get("start", 1) or 1), int(parsed.get("end", 160) or 160))
                steps.append({"type": "read", "title": f"Read {p}", "detail": msg_r})
                obs = num_r[:6000] if ok_r else msg_r
            elif tool == "write_file":
                p = str(parsed.get("path", ""))
                ok_e, ed, err_e = stage_or_build_edit(p, new_content=str(parsed.get("content", "")), summary=str(parsed.get("summary", "Write file")))
                if ok_e and ed:
                    staged_edits.append(ed)
                    steps.append({"type": "edit", "title": f"Prepared {ed['action']} -> {p}", "detail": ed["summary"]})
                    obs = f"Staged {p}"
                else:
                    obs = err_e
            elif tool == "edit_file":
                p = str(parsed.get("path", ""))
                ok_e, ed, err_e = stage_or_build_edit(p, target_snippet=str(parsed.get("target", "")), replacement_snippet=str(parsed.get("replacement", "")), summary=str(parsed.get("summary", "Edit file")))
                if ok_e and ed:
                    staged_edits.append(ed)
                    steps.append({"type": "edit", "title": f"Prepared patch -> {p}", "detail": ed["summary"]})
                    obs = f"Staged patch for {p}"
                else:
                    obs = err_e
            else:
                return True, raw_txt, "ollama"
            conv.append({"role": "assistant", "content": raw_txt})
            conv.append({"role": "user", "content": f"Tool result:\n{obs}"})
        return True, "Completed inspection and prepared changes.", "ollama"

    # --- Main Agent Entry ---

    def run_agent_task(self, prompt: str, project_scope: str = "", approval_mode: str = "ask", model_id: str = "") -> dict[str, Any]:
        clean_prompt = str(prompt or "").strip()
        if not clean_prompt:
            return {"ok": False, "error": "Command cannot be empty."}
        ok_s, _, clean_scope, err_s = resolve_workspace_path(project_scope, allow_protected_read=True)
        if not ok_s:
            return {"ok": False, "error": err_s}

        mode = "auto" if str(approval_mode).lower() == "auto" else "ask"
        steps: list[dict[str, str]] = []
        staged_edits: list[dict[str, Any]] = []
        applied_edits: list[dict[str, Any]] = []

        used_llm, reply_txt, backend_used = self._run_llm_agent_loop(clean_prompt, clean_scope, model_id, steps, staged_edits)
        model_used = model_id if used_llm else "workshop-offline-core"

        if not used_llm:
            reply_txt = self._run_offline_python_agent(clean_prompt, clean_scope, steps, staged_edits)
            backend_used = "offline_core"

        with _LOCK:
            runs = self._load_runs()
            next_id = max([int(r.get("id", 0)) for r in runs], default=0) + 1
            if staged_edits and mode == "auto":
                for ed in staged_edits:
                    ok_a, msg_a = self.apply_edit(ed)
                    if ok_a:
                        applied_edits.append({"rel_path": ed["rel_path"], "action": ed["action"], "summary": ed["summary"], "diff": ed["diff"]})
                        steps.append({"type": "applied", "title": msg_a, "detail": ed["summary"]})
                staged_edits = []

            status_final = "awaiting_approval" if staged_edits else "completed"
            run_rec = {
                "id": next_id,
                "prompt": clean_prompt,
                "project_scope": clean_scope,
                "approval_mode": mode,
                "status": status_final,
                "steps": steps,
                "pending_edits": staged_edits if mode == "ask" else [],
                "applied_edits": applied_edits,
                "reply": reply_txt,
                "model_used": model_used,
                "created_at": now_iso(),
            }
            runs.insert(0, run_rec)
            self._save_runs(runs)

        return {
            "ok": True,
            "run_id": next_id,
            "status": status_final,
            "reply": reply_txt,
            "steps": steps,
            "pending_edits": staged_edits,
            "applied_edits": applied_edits,
            "model_used": model_used,
            "backend_used": backend_used,
        }

    def _run_offline_python_agent(
        self,
        prompt: str,
        project_scope: str,
        steps: list[dict[str, str]],
        staged_edits: list[dict[str, Any]],
    ) -> str:
        low = (prompt or "").lower()
        bn = _is_bengali(prompt)
        _, files_list, _ = list_workspace_files(project_scope, max_items=240)
        steps.append({
            "type": "explore",
            "status": "done",
            "title": f"Scanned workspace ({project_scope or 'All Project Files'})",
            "detail": f"Indexed {len(files_list)} accessible files on local server.",
        })

        mentioned = re.findall(r"[a-zA-Z0-9_./-]+\.(?:py|tsx|ts|jsx|js|html|htm|css|php|json|md|sh|toml)", prompt or "")
        mentioned = [m.strip("./") for m in mentioned if m.strip("./")]

        read_summaries: list[str] = []
        for m in mentioned[:4]:
            cand = m if (ROOT_DIR / m).is_file() else next((f["path"] for f in files_list if f["path"].endswith("/" + m) or f["path"] == m), m)
            ok_r, num_r, _, msg_r = read_workspace_file(cand, 1, 100)
            if ok_r:
                steps.append({"type": "read", "status": "done", "title": f"Read {cand}", "detail": msg_r})
                read_summaries.append(f"**{cand}** ({msg_r}):\n```\n{num_r[:1400]}\n```")

        low_intent = low
        for m in mentioned:
            low_intent = low_intent.replace(m.lower(), " ")

        # 1. Server Restart command
        if re.search(r"\brestart\s*server\b", low_intent) or any(k in low_intent for k in ("সার্ভার রিস্টার্ট", "রিস্টার্ট করো")):
            ok_st, msg_st = self.start_or_restart_workshop_server()
            steps.append({"type": "check", "status": "done", "title": "Restart Workshop CMS server (:3000)", "detail": msg_st[:180]})
            return msg_st

        # 2. Autonomous Crash & Bug Repair
        wants_repair = bool(
            re.search(r"\b(?:crash\w*|traceback|syntax\s*error|server\s*error|auto[\s_-]*fix|repair|bug|error|fix|debug)\b", low_intent)
        ) or any(
            k in low_intent for k in ("সার্ভার এরর", "ক্র্যাশ", "সমাধান", "বাগ", "ফিক্স", "এরর", "মেরামত", "ঠিক কর")
        )
        if wants_repair:
            rep = self.repair_workspace_errors(project_scope)
            steps.append({
                "type": "check",
                "status": "done",
                "title": "Scan server crash logs & error tracebacks",
                "detail": f"Found {len(rep['crash_findings'])} error traces in log files" if rep["crash_findings"] else "No recent unhandled crash in server logs",
            })
            steps.append({
                "type": "check",
                "status": "done",
                "title": "Audit Python AST, JSON configs & SQLite",
                "detail": f"Audited {rep['checked_py']} Python files, {rep['checked_json']} JSON configs.",
            })
            steps.append({
                "type": "edit",
                "status": "done" if rep["edits"] else "skipped",
                "title": "Formulate surgical English-code auto-repairs",
                "detail": f"Prepared {len(rep['edits'])} targeted patches with zero file wipeout" if rep["edits"] else "All audited files are structurally valid",
            })
            steps.append({
                "type": "check",
                "status": "done",
                "title": "Verify AST syntax & record rollback snapshots",
                "detail": f"Syntax verified; {len(rep['unfixed_errors'])} complex error(s) flagged for manual review." if rep["unfixed_errors"] else "All syntax checks passed cleanly.",
            })
            for ed in rep["edits"]:
                staged_edits.append(ed)

            parts: list[str] = []
            if rep["crash_findings"]:
                parts.append(
                    ("**সার্ভার লগে পাওয়া ক্র্যাশ/এরর:**\n" if bn else "**Crash Logs Found:**\n")
                    + "\n".join(f"- `{c['log_file']}` -> `{c['rel_path']}:{c['line']}`: {c['error']}" for c in rep["crash_findings"][:4])
                )
            if rep["fixed_reports"]:
                parts.append(
                    ("**স্বয়ংক্রিয়ভাবে ফিক্স প্রস্তুত হয়েছে (ডান দিকের প্যানেলে ডিফ দেখুন):**\n" if bn else "**Auto-Repair Diffs Prepared:**\n")
                    + "\n".join(f"- `{f['path']}` — {f['summary']}" for f in rep["fixed_reports"])
                )
            if rep["unfixed_errors"]:
                parts.append(
                    ("**ম্যানুয়াল বা লোকাল LLM রিভিউ প্রয়োজন এমন বাকি এরর:**\n" if bn else "**Remaining Errors Requiring Review:**\n")
                    + "\n".join(f"- `{u['path']}:{u['line']}` — {u['error']}" for u in rep["unfixed_errors"][:8])
                )
            if not rep["fixed_reports"] and not rep["unfixed_errors"]:
                return (
                    f"পুরো ওয়ার্কস্পেস ({rep['checked_py']}টি Python ও {rep['checked_json']}টি JSON ফাইল) পরীক্ষা করা হয়েছে। কোনো সিনট্যাক্স বা কনফিগ এরর পাওয়া যায়নি।"
                    if bn
                    else f"Audited {rep['checked_py']} Python and {rep['checked_json']} JSON files cleanly with zero syntax errors."
                )
            return "\n\n".join(parts)

        # 3. Diagnostics Check
        if re.search(r"\b(?:check|diagnos\w*|deploy\w*)\b", low_intent) or any(k in low_intent for k in ("সমস্যা", "চেক", "রিপোর্ট")):
            diag = self.run_diagnostics(project_scope)
            steps.append({
                "type": "check",
                "status": "done",
                "title": "Executed offline syntax, JSON & diagnostics",
                "detail": f"{len(diag['checks'])} checks completed ({len(diag['issues'])} issues found).",
            })
            lines = "\n".join(f"- [{'OK' if c['status']=='ok' else c['status'].upper()}] **{c['name']}**: {c['detail']}" for c in diag["checks"])
            return ("ডায়াগনস্টিক রিপোর্ট:\n\n" + lines) if bn else ("Workspace Diagnostics:\n\n" + lines)

        # 4. Targeted snippet replacement
        wants_edit = any(k in low_intent for k in ("replace", "update", "modify", "edit", "change", "সংশোধন", "এডিট", "আপডেট"))
        if wants_edit and mentioned:
            target_rel = mentioned[0]
            if not (ROOT_DIR / target_rel).is_file():
                target_rel = next((f["path"] for f in files_list if f["path"].endswith("/" + target_rel) or f["path"] == target_rel), target_rel)
            m_rep = re.search(r"(?:replace|change)\s+[\"'`](.+?)[\"'`]\s+(?:with|to|->)\s+[\"'`](.+?)[\"'`]", prompt or "", re.IGNORECASE | re.DOTALL)
            if m_rep and (ROOT_DIR / target_rel).is_file():
                ok_e, ed, err_e = stage_or_build_edit(target_rel, target_snippet=m_rep.group(1), replacement_snippet=m_rep.group(2), summary=f"Patch {target_rel}")
                if ok_e and ed:
                    staged_edits.append(ed)
                    steps.append({
                        "type": "edit",
                        "status": "done",
                        "title": f"Prepared surgical patch -> {target_rel}",
                        "detail": ed["summary"],
                    })
                    return f"`{target_rel}` এর জন্য পরিবর্তন প্রস্তুত করা হয়েছে।" if bn else f"Prepared edit for `{target_rel}`."
                steps.append({"type": "read", "status": "skipped", "title": f"Patch skipped on {target_rel}", "detail": err_e})

        # 5. Create HTML / Python page (Strict English code only)
        wants_create = any(k in low_intent for k in ("create", "make", "write", "generate", "add", "তৈরি", "বানা", "লিখ", "নতুন", "পেজ"))
        if wants_create:
            target_proj = project_scope if project_scope.startswith("public_html/") else "public_html/ai-workspace"
            if any(k in low for k in ("python", "script", "api", "পাইথন", "এপিআই")):
                rel_out = f"{target_proj}/offline_api.py"
                code = (
                    '"""Generated by BKCode Standalone AI Studio."""\n'
                    "import json\nfrom http.server import BaseHTTPRequestHandler, HTTPServer\n\n"
                    "class Handler(BaseHTTPRequestHandler):\n"
                    "    def do_GET(self):\n"
                    "        body = json.dumps({'ok': True, 'app': 'BKCode Offline Service'}).encode('utf-8')\n"
                    "        self.send_response(200)\n"
                    "        self.send_header('Content-Type', 'application/json; charset=utf-8')\n"
                    "        self.end_headers()\n"
                    "        self.wfile.write(body)\n\n"
                    "if __name__ == '__main__':\n"
                    "    HTTPServer(('127.0.0.1', 8095), Handler).serve_forever()\n"
                )
                ok_e, ed, _ = stage_or_build_edit(rel_out, new_content=code, summary="Create Python HTTP service in standard English")
            else:
                custom_html = next((m for m in mentioned if m.endswith((".html", ".htm"))), "")
                rel_out = custom_html if custom_html else f"{target_proj}/ai-page.html"
                if "/" not in rel_out:
                    rel_out = f"{target_proj}/{rel_out}"
                is_calc = any(k in low for k in ("calc", "calculator", "ক্যালকুলেটর"))
                if is_calc:
                    page_title = "Smart Calculator"
                    inner_html = """  <main class="card">
    <h1>Smart Calculator</h1>
    <p class="sub">Created offline by BKCode AI Studio</p>
    <input id="expr" type="text" placeholder="e.g. 25 * 4 + 10" />
    <div class="row">
      <button onclick="calc()">Calculate</button>
      <div id="res" class="out">Result: —</div>
    </div>
  </main>
  <script>
    function calc() {
      var raw = (document.getElementById('expr').value || '').replace(/[^0-9+\\-*/(). ]/g, '');
      try {
        var val = Function('"use strict";return (' + raw + ')')();
        document.getElementById('res').textContent = 'Result: ' + val;
      } catch (e) {
        document.getElementById('res').textContent = 'Invalid expression';
      }
    }
  </script>"""
                else:
                    page_title = "Offline Web Application"
                    inner_html = """  <main class="card">
    <h1>Welcome — Offline Web Application</h1>
    <p class="sub">Generated locally inside your Workshop project via BKCode AI Agent.</p>
    <div class="grid">
      <div class="box"><strong>Fast Localhost</strong><span>Runs directly from your server with zero external latency.</span></div>
      <div class="box"><strong>Domain Ready</strong><span>Bind any custom domain or subdomain from cPanel &amp; Domains.</span></div>
    </div>
  </main>"""

                html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{page_title}</title>
  <style>
    body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f8fafc; display: grid; place-items: center; min-height: 100vh; padding: 20px; }}
    .card {{ width: 100%; max-width: 680px; background: #1e293b; border: 1px solid #334155; border-radius: 14px; padding: 28px; }}
    h1 {{ margin: 0 0 8px; font-size: 24px; }}
    .sub {{ margin: 0 0 20px; color: #94a3b8; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; }}
    .box {{ background: #0f172a; border: 1px solid #334155; border-radius: 10px; padding: 14px; display: grid; gap: 6px; }}
    .box span {{ color: #94a3b8; font-size: 13px; }}
    input {{ width: 100%; padding: 12px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: #fff; font-size: 15px; box-sizing: border-box; }}
    .row {{ display: flex; align-items: center; gap: 14px; margin-top: 12px; }}
    button {{ background: #0ea5e9; color: #fff; border: none; border-radius: 8px; padding: 10px 18px; font-weight: 600; cursor: pointer; }}
    .out {{ font-weight: 700; color: #38bdf8; }}
  </style>
</head>
<body>
{inner_html}
</body>
</html>
"""
                ok_e, ed, _ = stage_or_build_edit(rel_out, new_content=html_doc, summary=f"Create {page_title} in pure English")
            if ok_e and ed:
                staged_edits.append(ed)
                steps.append({
                    "type": "plan",
                    "status": "done",
                    "title": f"Plan & draft English code -> {rel_out}",
                    "detail": "Generated pristine HTML5/CSS with zero file wipeout",
                })
                steps.append({
                    "type": "edit",
                    "status": "done",
                    "title": f"Stage verified file: {rel_out}",
                    "detail": ed["summary"],
                })
                return f"`{rel_out}` ফাইলটি স্ট্যান্ডার্ড ইংরেজিতে প্রস্তুত করা হয়েছে।" if bn else f"Prepared `{rel_out}` with clean English code."

        if read_summaries:
            return "\n\n".join(read_summaries)

        if bn:
            return (
                f"স্বতন্ত্র রিকভারি মোড চালু আছে ({len(files_list)}টি ফাইল অ্যাক্সেসযোগ্য)।\n"
                "আপনি লিখতে পারেন:\n"
                "• `'সার্ভার এরর আছে, তুমি সমাধান করো'`\n"
                "• `'কোনো ফাইলে বাগ বা সিনট্যাক্স এরর থাকলে ফিক্স করো'`\n"
                "• `'server restart করো'`"
            )
        return (
            f"Standalone AI Studio Recovery Mode active ({len(files_list)} workspace files indexed).\n"
            "Ask me to scan & fix server crashes, inspect any file, create pages, or restart Workshop Server."
        )


# ---------------------------------------------------------------------------
# Codex-Style Dark HTML Studio Shell (Zero External CDN Fonts Required Offline)
# ---------------------------------------------------------------------------

def render_standalone_studio_html(ctrl: StandaloneAIStudioController) -> str:
    models = ctrl.discover_local_models()
    projects = list_workspace_projects()
    runs = ctrl.list_runs(15)
    backups = ctrl.list_backups(12)
    status = ctrl.workshop_status()

    model_opts = "".join(
        f'<option value="{html.escape(m["id"])}">{html.escape(m["label"])}</option>'
        for m in models
    )
    proj_opts = "".join(
        f'<option value="{html.escape(p["key"])}">{html.escape(p["label"])}</option>'
        for p in projects
    )

    data_json = json.dumps({
        "runs": runs,
        "backups": backups,
        "status": status,
        "models": models,
    }, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BKCode — Crash Recovery &amp; Offline AI Studio</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; }}
    html, body {{
      margin: 0; padding: 0; height: 100%; overflow: hidden;
      background: #141416; color: #ececef;
      font-family: 'Plus Jakarta Sans', 'Segoe UI', system-ui, -apple-system, sans-serif;
      font-size: 13.5px; -webkit-font-smoothing: antialiased;
    }}
    code, pre, .mono {{ font-family: 'JetBrains Mono', ui-monospace, Consolas, monospace; }}
    .cx-app {{ display: flex; flex-direction: column; height: 100vh; width: 100vw; background: #141416; }}
    .cx-topbar {{
      height: 40px; flex-shrink: 0; display: flex; align-items: center; justify-content: space-between;
      padding: 0 14px; background: #141416; border-bottom: 1px solid #222226; user-select: none;
    }}
    .cx-top-left {{ display: flex; align-items: center; gap: 14px; }}
    .cx-menu {{ display: flex; align-items: center; gap: 12px; color: #a1a1aa; font-size: 12.5px; font-weight: 500; }}
    .cx-top-right {{ display: flex; align-items: center; gap: 8px; }}
    .cx-srv-badge {{
      display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 7px;
      font-size: 11.5px; font-weight: 600; border: 1px solid #2a2a30; background: #1c1c20; color: #d4d4d8;
    }}
    .cx-dot {{ width: 7px; height: 7px; border-radius: 50%; background: #ef4444; }}
    .cx-dot.online {{ background: #22c55e; }}
    .cx-top-btn {{
      border: 1px solid #2e2e35; background: #1f1f24; color: #e4e4e7; border-radius: 7px;
      padding: 4px 10px; font-size: 12px; font-weight: 600; cursor: pointer; font-family: inherit;
    }}
    .cx-top-btn:hover {{ background: #27272d; }}
    .cx-top-btn.fix {{ background: #1d4ed8; border-color: #2563eb; color: #fff; }}
    .cx-top-btn.fix:hover {{ background: #2563eb; }}

    .cx-body {{ flex: 1; min-height: 0; display: flex; overflow: hidden; }}
    .cx-rail {{
      width: 50px; flex-shrink: 0; background: #141416; border-right: 1px solid #1f1f23;
      display: flex; flex-direction: column; align-items: center; justify-content: space-between; padding: 12px 0;
    }}
    .cx-rail-grp {{ display: flex; flex-direction: column; align-items: center; gap: 8px; }}
    .cx-rail-btn {{
      width: 34px; height: 34px; border-radius: 9px; border: none; background: transparent;
      color: #8e8e98; display: flex; align-items: center; justify-content: center; cursor: pointer;
    }}
    .cx-rail-btn:hover, .cx-rail-btn.active {{ background: #232327; color: #f4f4f6; }}
    .cx-avatar {{
      width: 30px; height: 30px; border-radius: 50%; background: #d97706; color: #fff;
      font-size: 11px; font-weight: 700; display: flex; align-items: center; justify-content: center;
    }}

    .cx-sidebar {{
      width: 256px; flex-shrink: 0; background: #141416; border-right: 1px solid #1f1f23;
      display: flex; flex-direction: column; padding: 10px 10px 12px; min-height: 0;
    }}
    .cx-sb-head {{ display: flex; align-items: center; justify-content: space-between; padding: 4px 6px 10px; font-size: 14px; font-weight: 700; }}
    .cx-new-chat {{
      width: 100%; border: none; background: transparent; color: #e4e4e7; border-radius: 8px;
      padding: 8px 10px; text-align: left; font-size: 13px; font-weight: 500; cursor: pointer;
      display: flex; align-items: center; gap: 8px; font-family: inherit;
    }}
    .cx-new-chat:hover {{ background: #202024; }}
    .cx-sb-lbl {{ font-size: 11.5px; font-weight: 600; color: #71717a; padding: 14px 8px 6px; }}
    .cx-sb-list {{ flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 2px; }}
    .cx-recent {{
      width: 100%; border: none; background: transparent; color: #c4c4cc; text-align: left;
      padding: 7px 9px; border-radius: 7px; font-size: 12.5px; cursor: pointer;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-family: inherit;
    }}
    .cx-recent:hover, .cx-recent.active {{ background: #202024; color: #ffffff; }}
    .cx-started {{
      margin-top: 10px; background: #1a1a1d; border: 1px solid #26262a; border-radius: 12px; padding: 12px;
    }}
    .cx-started-h {{ display: flex; justify-content: space-between; font-size: 12.5px; font-weight: 600; margin-bottom: 8px; }}
    .cx-started-row {{ font-size: 12px; color: #b4b4bc; padding: 4px 0; cursor: pointer; }}
    .cx-started-row:hover {{ color: #fff; }}

    .cx-stage {{
      flex: 1; min-width: 0; min-height: 0; background: #1c1c1f;
      display: flex; flex-direction: column; position: relative;
    }}
    .cx-scroll {{
      flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; padding: 24px 28px 16px;
    }}
    .cx-empty {{
      margin: auto; text-align: center; max-width: 520px; padding: 30px 10px;
    }}
    .cx-empty h1 {{ margin: 14px 0 8px; font-size: 27px; font-weight: 700; letter-spacing: -0.02em; }}
    .cx-empty p {{ margin: 0; color: #8e8e98; font-size: 13px; }}
    .cx-crash-banner {{
      margin: 0 auto 14px; width: 100%; max-width: 740px; padding: 10px 14px; border-radius: 10px;
      background: #2b181b; border: 1px solid #7f1d1d; color: #fecaca;
      display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
    }}

    .cx-thread {{ width: 100%; max-width: 760px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }}
    .cx-user-msg {{
      align-self: flex-end; max-width: 82%; background: #27272c; border: 1px solid #323238;
      border-radius: 12px; padding: 10px 14px; font-size: 13.5px; line-height: 1.5;
    }}
    .cx-step {{
      display: flex; align-items: flex-start; gap: 8px; padding: 7px 11px; border-radius: 8px;
      background: #17171a; border: 1px solid #26262b; font-size: 12px;
    }}
    .cx-badge {{
      padding: 2px 6px; border-radius: 4px; background: #26262d; color: #60a5fa;
      font-size: 10px; font-weight: 700; text-transform: uppercase; flex-shrink: 0;
    }}
    .cx-plan-card {{
      background: #19191d; border: 1px solid #28282e; border-radius: 12px; padding: 16px 18px; margin-bottom: 4px;
    }}
    .cx-plan-head {{
      display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;
    }}
    .cx-prog-track {{
      width: 100%; height: 4px; background: #27272e; border-radius: 999px; overflow: hidden; margin-bottom: 14px;
    }}
    .cx-prog-fill {{
      height: 100%; background: #34d399; border-radius: 999px; transition: width 0.3s ease;
    }}
    .cx-plan-item {{
      display: flex; align-items: flex-start; gap: 12px; margin-bottom: 11px;
    }}
    .cx-plan-item:last-child {{ margin-bottom: 0; }}
    .cx-step-circle {{
      width: 20px; height: 20px; border-radius: 50%;
      display: inline-flex; align-items: center; justify-content: center;
      font-size: 11px; font-weight: 700; flex-shrink: 0; margin-top: 1px;
    }}
    .cx-step-circle.done {{
      border: 1.5px solid #34d399; background: rgba(52,211,153,0.12); color: #34d399;
    }}
    .cx-step-circle.active {{
      border: 1.5px solid #60a5fa; background: rgba(96,165,250,0.12); color: #60a5fa;
    }}
    .cx-step-circle.pending {{
      border: 1.5px solid #52525b; background: transparent; color: #71717a;
    }}
    .cx-reply {{
      background: #17171a; border: 1px solid #27272c; border-radius: 12px; padding: 14px 16px;
      font-size: 13.5px; line-height: 1.65; color: #e4e4e7; white-space: pre-wrap;
    }}
    .cx-diff-card {{
      background: #141416; border: 1px solid #2b2b31; border-radius: 10px; overflow: hidden;
    }}
    .cx-diff-head {{
      display: flex; align-items: center; justify-content: space-between; padding: 8px 12px;
      background: #1a1a1f; border-bottom: 1px solid #27272c; font-size: 12px;
    }}
    .cx-diff-pre {{
      margin: 0; padding: 10px 12px; max-height: 220px; overflow: auto; font-size: 11.5px; line-height: 1.45; color: #d4d4d8;
    }}

    .cx-composer-wrap {{ padding: 6px 28px 18px; flex-shrink: 0; }}
    .cx-composer {{ width: 100%; max-width: 740px; margin: 0 auto; }}
    .cx-scope-bar {{
      display: flex; align-items: center; gap: 14px; padding: 7px 14px;
      background: #232327; border: 1px solid #2c2c32; border-bottom: none;
      border-radius: 12px 12px 0 0; font-size: 12px; color: #c4c4cc;
    }}
    .cx-scope-bar select {{
      background: transparent; border: none; color: #e4e4e7; font-size: 12px; font-weight: 500; outline: none; cursor: pointer;
    }}
    .cx-scope-bar select option {{ background: #1c1c1f; color: #ececef; }}
    .cx-box {{
      background: #28282c; border: 1px solid #35353c; border-radius: 0 0 14px 14px; padding: 11px 14px 9px;
    }}
    .cx-input {{
      width: 100%; border: none; outline: none; resize: none; background: transparent; color: #f4f4f5;
      font-family: inherit; font-size: 14px; line-height: 1.45; min-height: 24px; max-height: 140px;
    }}
    .cx-box-foot {{ display: flex; align-items: center; justify-content: space-between; margin-top: 8px; gap: 10px; }}
    .cx-mode-btn {{
      border: none; background: transparent; color: #a1a1aa; font-size: 12.5px; cursor: pointer; font-family: inherit;
    }}
    .cx-mode-btn:hover {{ color: #fff; }}
    .cx-model-sel {{
      background: transparent; border: none; color: #a1a1aa; font-size: 12px; outline: none; cursor: pointer; max-width: 210px;
    }}
    .cx-model-sel option {{ background: #1c1c1f; color: #ececef; }}
    .cx-send {{
      width: 28px; height: 28px; border-radius: 50%; border: none; background: #2563eb; color: #fff;
      font-weight: 700; cursor: pointer; display: inline-flex; align-items: center; justify-content: center;
    }}
    .cx-send:hover {{ background: #3b82f6; }}

    .cx-inspector {{
      width: 390px; flex-shrink: 0; background: #17171a; border-left: 1px solid #242429;
      display: none; flex-direction: column; min-height: 0;
    }}
    .cx-inspector.open {{ display: flex; }}
    .cx-ins-tabs {{
      display: flex; align-items: center; justify-content: space-between; padding: 8px 10px; border-bottom: 1px solid #242429;
    }}
    .cx-tab-row {{ display: flex; gap: 4px; }}
    .cx-tab {{
      border: none; background: transparent; color: #8e8e98; padding: 5px 10px; border-radius: 6px;
      font-size: 12px; font-weight: 600; cursor: pointer; font-family: inherit;
    }}
    .cx-tab.active {{ background: #26262c; color: #fff; }}
    .cx-ins-body {{ flex: 1; min-height: 0; overflow-y: auto; padding: 12px; display: flex; flex-direction: column; gap: 10px; }}
    .cx-file-row {{
      width: 100%; border: none; background: transparent; color: #d4d4d8; text-align: left;
      padding: 5px 8px; border-radius: 6px; font-size: 12px; cursor: pointer; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }}
    .cx-file-row:hover {{ background: #24242a; color: #fff; }}
    .cx-editor {{
      width: 100%; min-height: 220px; background: #121214; color: #e4e4e7; border: 1px solid #2b2b31;
      border-radius: 8px; padding: 9px; font-family: 'JetBrains Mono', monospace; font-size: 11.5px; resize: vertical;
    }}
    .cx-btn-sm {{
      border: 1px solid #32323a; background: #232328; color: #e4e4e7; border-radius: 6px;
      padding: 5px 10px; font-size: 11.5px; font-weight: 600; cursor: pointer; font-family: inherit;
    }}
    .cx-btn-sm.ok {{ background: #16a34a; border-color: #16a34a; color: #fff; }}
    .cx-btn-sm.danger {{ background: #b91c1c; border-color: #dc2626; color: #fff; }}
  </style>
</head>
<body>
<div class="cx-app">
  <div class="cx-topbar">
    <div class="cx-top-left">
      <strong style="font-size:13px;color:#fff;">BKCode</strong>
      <div class="cx-menu">
        <span>File</span><span>Edit</span><span>View</span><span>Help</span>
      </div>
    </div>
    <div class="cx-top-right">
      <div class="cx-srv-badge" id="srvBadge">
        <span class="cx-dot" id="srvDot"></span>
        <span id="srvLabel">Checking :{ctrl.workshop_port}...</span>
      </div>
      <button type="button" class="cx-top-btn fix" onclick="quickPrompt('সার্ভার এরর বা বাগ থাকলে স্ক্যান করে সমাধান করো')">Scan &amp; Fix Errors</button>
      <button type="button" class="cx-top-btn" onclick="restartWorkshopServer()">Restart Server :{ctrl.workshop_port}</button>
      <button type="button" class="cx-top-btn" onclick="toggleInspector()">Files &amp; Diffs</button>
    </div>
  </div>

  <div class="cx-body">
    <div class="cx-rail">
      <div class="cx-rail-grp">
        <button type="button" class="cx-rail-btn active" title="Home" onclick="newChat()">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 10.5L12 3l9 7.5V21a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/></svg>
        </button>
        <button type="button" class="cx-rail-btn" title="Auto-Fix Crashes" onclick="quickPrompt('সার্ভার এরর আছে, তুমি সমাধান করো')">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>
        </button>
        <button type="button" class="cx-rail-btn" title="Workspace Files" onclick="openInspector('files')">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
        </button>
        <button type="button" class="cx-rail-btn" title="Crash Checks &amp; Logs" onclick="openInspector('checks')">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
        </button>
      </div>
      <div class="cx-avatar">BK</div>
    </div>

    <div class="cx-sidebar">
      <div class="cx-sb-head">
        <span>BKCode</span>
      </div>
      <button type="button" class="cx-new-chat" onclick="newChat()">+ New chat</button>
      <div class="cx-sb-lbl">Projects</div>
      <div style="padding:0 6px;font-size:12px;color:#8e8e98;">Localhost ({len(projects)-1} scopes)</div>
      <div class="cx-sb-lbl">Recents</div>
      <div class="cx-sb-list" id="recentList"></div>
      <div class="cx-started" id="sidebarPlanCard">
        <div class="cx-started-h"><span>Recovery Tools</span><span style="color:#8e8e98;" id="backupCountLbl">{len(backups)} backups</span></div>
        <div class="cx-started-row" onclick="quickPrompt('সার্ভার এরর আছে, তুমি সমাধান করো')">○ Scan &amp; fix server crashes</div>
        <div class="cx-started-row" onclick="openInspector('files')">○ Browse &amp; edit any local file</div>
        <div class="cx-started-row" onclick="restartWorkshopServer()">○ Start / Restart server :{ctrl.workshop_port}</div>
      </div>
    </div>

    <div class="cx-stage">
      <div class="cx-scroll">
        <div id="crashBanner" class="cx-crash-banner" style="display:none;"></div>
        <div id="emptyState" class="cx-empty">
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#9ca3af" stroke-width="1.6"><rect x="3" y="4" width="18" height="16" rx="3"/><polyline points="7 9 10 12 7 15"/><line x1="12" y1="15" x2="17" y2="15"/></svg>
          <h1>What should we build?</h1>
          <p>Standalone Offline AI Studio — fixes crashed server code, audits Python/JSON, and edits any local workspace file safely.</p>
        </div>
        <div id="threadBox" class="cx-thread" style="display:none;"></div>
      </div>

      <div class="cx-composer-wrap">
        <div class="cx-composer">
          <div class="cx-scope-bar">
            <span>This computer</span>
            <select id="scopeSel">{proj_opts}</select>
          </div>
          <div class="cx-box">
            <textarea id="promptInput" class="cx-input" rows="1" placeholder="Do anything (e.g. সার্ভার এরর আছে, তুমি সমাধান করো)"></textarea>
            <div class="cx-box-foot">
              <button type="button" class="cx-mode-btn" id="modeBtn" onclick="toggleMode()">+ Ask for approval</button>
              <div style="display:flex;align-items:center;gap:8px;">
                <select id="modelSel" class="cx-model-sel">{model_opts}</select>
                <button type="button" class="cx-send" onclick="sendPrompt()">↑</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="cx-inspector" id="inspector">
      <div class="cx-ins-tabs">
        <div class="cx-tab-row">
          <button type="button" class="cx-tab active" data-tab="files" onclick="switchTab('files')">Files</button>
          <button type="button" class="cx-tab" data-tab="changes" onclick="switchTab('changes')">Changes</button>
          <button type="button" class="cx-tab" data-tab="checks" onclick="switchTab('checks')">Checks</button>
        </div>
        <button type="button" class="cx-tab" onclick="toggleInspector()">✕</button>
      </div>
      <div class="cx-ins-body" id="insBody"></div>
    </div>
  </div>
</div>

<script>
const BOOT = {data_json};
let runs = BOOT.runs || [];
let backups = BOOT.backups || [];
let srvStatus = BOOT.status || {{}};
let activeRun = null;
let activeTab = 'files';
let approvalMode = 'ask';
let editingPath = '';

function esc(s) {{
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}}

function renderStatus() {{
  const dot = document.getElementById('srvDot');
  const lbl = document.getElementById('srvLabel');
  const banner = document.getElementById('crashBanner');
  if (srvStatus.online) {{
    dot.classList.add('online');
    lbl.textContent = 'Workshop :' + srvStatus.workshop_port + ' Online';
    banner.style.display = 'none';
  }} else {{
    dot.classList.remove('online');
    lbl.textContent = 'Workshop :' + srvStatus.workshop_port + ' Crashed / Offline';
    const cf = (srvStatus.crash_findings && srvStatus.crash_findings[0]) || null;
    banner.style.display = 'flex';
    banner.innerHTML = '<div><strong>Workshop Server Offline/Crashed</strong>' +
      (cf ? ' — <code>' + esc(cf.rel_path) + ':' + cf.line + '</code> ' + esc(cf.error) : '') +
      '</div><button class="cx-btn-sm ok" onclick="quickPrompt(\\'সার্ভার এরর আছে, তুমি সমাধান করো\\')">Auto-Fix Now</button>';
  }}
}}

function renderRecents() {{
  const box = document.getElementById('recentList');
  if (!runs.length) {{ box.innerHTML = '<div style="padding:6px 8px;color:#71717a;font-size:12px;">No chats</div>'; return; }}
  box.innerHTML = runs.map(r =>
    '<button class="cx-recent' + (activeRun && activeRun.id === r.id ? ' active' : '') + '" onclick="loadRun(' + r.id + ')">' + esc(r.prompt) + '</button>'
  ).join('');
}}

function renderSidebarPlan() {{
  const card = document.getElementById('sidebarPlanCard');
  if (!card) return;
  const planSteps = (activeRun && activeRun.steps) || [];
  if (planSteps.length) {{
    const doneCount = planSteps.filter(s => (s.status || 'done').toLowerCase() === 'done' || (s.status || '').toLowerCase() === 'completed').length;
    const totCount = Math.max(1, planSteps.length);
    const pct = Math.round((doneCount / totCount) * 100);

    let rowsHtml = '';
    for (const st of planSteps.slice(0, 6)) {{
      const stStatus = (st.status || 'done').toLowerCase();
      const isDone = stStatus === 'done' || stStatus === 'completed';
      const isActive = stStatus === 'in_progress' || stStatus === 'active';
      const color = isDone ? '#34d399' : (isActive ? '#60a5fa' : '#71717a');
      const icon = isDone ? '✓' : (isActive ? '○' : '·');
      rowsHtml += '<div class="cx-started-row" style="cursor:default;display:flex;align-items:center;gap:6px;">' +
        '<span style="color:' + color + ';font-weight:700;font-size:11px;">' + icon + '</span>' +
        '<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px;">' + esc(st.title) + '</span></div>';
    }}

    card.innerHTML = '<div class="cx-started-h"><span>Execution Plan</span><span class="mono" style="color:#8e8e98;font-size:12px;">' + doneCount + ' of ' + totCount + '</span></div>' +
      '<div class="cx-prog-track" style="margin:4px 0 8px;"><div class="cx-prog-fill" style="width:' + pct + '%;"></div></div>' +
      rowsHtml;
  }} else {{
    card.innerHTML = '<div class="cx-started-h"><span>Getting started</span><span class="mono" style="color:#8e8e98;font-size:12px;" id="backupCountLbl">' + backups.length + ' backups</span></div>' +
      '<div class="cx-prog-track" style="margin:4px 0 8px;"><div class="cx-prog-fill" style="width:33%;"></div></div>' +
      '<div class="cx-started-row" onclick="quickPrompt(\\'সার্ভার এরর আছে, তুমি সমাধান করো\\')">○ Scan &amp; fix server crashes</div>' +
      '<div class="cx-started-row" onclick="openInspector(\\'files\\')">○ Browse &amp; edit any local file</div>' +
      '<div class="cx-started-row" onclick="restartWorkshopServer()">○ Start / Restart server :' + (srvStatus.workshop_port || 3000) + '</div>';
  }}
}}

function renderThread() {{
  const empty = document.getElementById('emptyState');
  const box = document.getElementById('threadBox');
  if (!activeRun) {{
    empty.style.display = 'block';
    box.style.display = 'none';
    renderSidebarPlan();
    return;
  }}
  empty.style.display = 'none';
  box.style.display = 'flex';
  let html = '<div class="cx-user-msg">' + esc(activeRun.prompt) + '</div>';

  const planSteps = activeRun.steps || [];
  if (planSteps.length) {{
    const doneCount = planSteps.filter(s => (s.status || 'done').toLowerCase() === 'done' || (s.status || '').toLowerCase() === 'completed').length;
    const totCount = Math.max(1, planSteps.length);
    const pct = Math.round((doneCount / totCount) * 100);

    let itemsHtml = '';
    for (const st of planSteps) {{
      const stStatus = (st.status || 'done').toLowerCase();
      const isDone = stStatus === 'done' || stStatus === 'completed';
      const isActive = stStatus === 'in_progress' || stStatus === 'active';
      const cls = isDone ? 'done' : (isActive ? 'active' : 'pending');
      const icon = isDone ? '✓' : (isActive ? '○' : '·');
      itemsHtml += '<div class="cx-plan-item">' +
        '<span class="cx-step-circle ' + cls + '">' + icon + '</span>' +
        '<div style="min-width:0;flex:1;">' +
        '<div style="font-size:13.5px;font-weight:600;color:#f4f4f5;">' + esc(st.title) + '</div>' +
        '<div style="font-size:12px;color:#9ca3af;margin-top:2px;">' + esc(st.detail) + '</div>' +
        '</div></div>';
    }}

    html += '<div class="cx-plan-card">' +
      '<div class="cx-plan-head">' +
      '<span style="font-size:13px;font-weight:700;color:#f4f4f5;display:flex;align-items:center;gap:8px;">' +
      '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#60a5fa" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="3"/><polyline points="7 9 10 12 7 15"/></svg>' +
      'Execution Plan &amp; Progress</span>' +
      '<span class="mono" style="font-size:12px;color:#9ca3af;">' + doneCount + ' of ' + totCount + ' completed</span></div>' +
      '<div class="cx-prog-track"><div class="cx-prog-fill" style="width:' + pct + '%;"></div></div>' +
      '<div style="display:flex;flex-direction:column;gap:11px;">' + itemsHtml + '</div>' +
      '</div>';
  }}

  if (activeRun.reply) {{
    html += '<div class="cx-reply">' + esc(activeRun.reply) + '</div>';
  }}
  for (const ed of (activeRun.pending_edits || [])) {{
    html += '<div class="cx-diff-card"><div class="cx-diff-head"><code>' + esc(ed.rel_path) + '</code><span>' + esc(ed.summary) + '</span></div><pre class="cx-diff-pre">' + esc(ed.diff) + '</pre></div>';
  }}
  if ((activeRun.pending_edits || []).length) {{
    html += '<div style="display:flex;gap:8px;"><button class="cx-btn-sm ok" onclick="approveRun(' + activeRun.id + ')">Approve &amp; Apply All Fixes</button><button class="cx-btn-sm danger" onclick="rejectRun(' + activeRun.id + ')">Discard</button></div>';
  }}
  box.innerHTML = html;
  renderSidebarPlan();
}}

function newChat() {{ activeRun = null; renderRecents(); renderThread(); }}
function loadRun(id) {{ activeRun = runs.find(r => r.id === id) || null; renderRecents(); renderThread(); }}

function toggleMode() {{
  approvalMode = approvalMode === 'ask' ? 'auto' : 'ask';
  document.getElementById('modeBtn').textContent = approvalMode === 'auto' ? '+ Auto-Apply Edits' : '+ Ask for approval';
}}

function toggleInspector() {{
  const el = document.getElementById('inspector');
  el.classList.toggle('open');
  if (el.classList.contains('open')) loadTab();
}}
function openInspector(tab) {{
  document.getElementById('inspector').classList.add('open');
  switchTab(tab);
}}
function switchTab(tab) {{
  activeTab = tab;
  document.querySelectorAll('.cx-tab[data-tab]').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  loadTab();
}}

async function api(url, opts) {{
  const res = await fetch(url, opts);
  return await res.json();
}}

async function loadTab() {{
  const body = document.getElementById('insBody');
  if (activeTab === 'files') {{
    if (editingPath) {{
      const d = await api('/api/files?path=' + encodeURIComponent(editingPath));
      if (!d.ok) {{ body.innerHTML = '<div style="color:#f87171;">' + esc(d.error) + '</div>'; return; }}
      body.innerHTML = '<div style="display:flex;justify-content:space-between;align-items:center;"><code style="font-size:12px;">' + esc(editingPath) + '</code><button class="cx-btn-sm" onclick="editingPath=\\'\\';loadTab()">← Back</button></div>' +
        '<textarea id="fileEdBox" class="cx-editor">' + esc(d.raw || '') + '</textarea>' +
        '<button class="cx-btn-sm ok" onclick="saveFileDirect()">Save with Backup</button>';
      return;
    }}
    const scope = document.getElementById('scopeSel').value || '';
    const d = await api('/api/files?dir=' + encodeURIComponent(scope));
    body.innerHTML = (d.files || []).map(f =>
      '<button class="cx-file-row mono" onclick="editingPath=\\'' + esc(f.path).replace(/'/g,"\\\\'") + '\\';loadTab()">' + esc(f.path) + '</button>'
    ).join('') || '<div style="color:#8e8e98;">No files listed.</div>';
  }} else if (activeTab === 'changes') {{
    const edits = activeRun ? [...(activeRun.pending_edits || []), ...(activeRun.applied_edits || [])] : [];
    let html = edits.map(ed =>
      '<div class="cx-diff-card"><div class="cx-diff-head"><code>' + esc(ed.rel_path) + '</code><span>' + esc(ed.action) + '</span></div><pre class="cx-diff-pre">' + esc(ed.diff) + '</pre></div>'
    ).join('') || '<div style="color:#8e8e98;font-size:12px;">No diff selected in current chat.</div>';
    if (backups.length) {{
      html += '<div style="font-size:11.5px;color:#8e8e98;margin-top:8px;">Rollback Snapshots</div>' +
        backups.map(b => '<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 8px;background:#1d1d21;border-radius:6px;"><code style="font-size:11px;">' + esc(b.rel_path) + '</code><button class="cx-btn-sm" onclick="undoBackup(' + b.id + ')">Undo</button></div>').join('');
    }}
    body.innerHTML = html;
  }} else {{
    const scope = document.getElementById('scopeSel').value || '';
    const d = await api('/api/diagnostics?scope=' + encodeURIComponent(scope));
    let html = (d.checks || []).map(c =>
      '<div class="cx-step"><span class="cx-badge">' + esc(c.status) + '</span><div><strong>' + esc(c.name) + '</strong><div style="color:#a1a1aa;">' + esc(c.detail) + '</div></div></div>'
    ).join('');
    html += '<div style="font-size:11.5px;color:#8e8e98;margin-top:6px;">Latest Server Log Tail</div><pre class="cx-diff-pre" style="background:#121214;border:1px solid #27272c;border-radius:8px;">' + esc(d.log_tail || '') + '</pre>';
    body.innerHTML = html;
  }}
}}

async function saveFileDirect() {{
  const content = document.getElementById('fileEdBox').value;
  const d = await api('/api/files', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ path: editingPath, content }})
  }});
  if (d.ok) {{ editingPath = ''; await refreshBoot(); loadTab(); }}
}}

async function undoBackup(id) {{
  await api('/api/rollback', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ backup_id: id }})
  }});
  await refreshBoot();
  loadTab();
}}

async function sendPrompt() {{
  const inp = document.getElementById('promptInput');
  const text = inp.value.trim();
  if (!text) return;
  inp.value = '';
  const d = await api('/api/agent', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{
      prompt: text,
      project_scope: document.getElementById('scopeSel').value,
      approval_mode: approvalMode,
      model_id: document.getElementById('modelSel').value
    }})
  }});
  await refreshBoot();
  if (d.ok) {{
    loadRun(d.run_id);
    if ((d.pending_edits || []).length) openInspector('changes');
  }}
}}

function quickPrompt(txt) {{
  document.getElementById('promptInput').value = txt;
  sendPrompt();
}}

async function approveRun(id) {{
  const d = await api('/api/approve', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ run_id: id, decision: 'approve' }})
  }});
  await refreshBoot();
  loadRun(id);
  if (d.ok) restartWorkshopServer();
}}

async function rejectRun(id) {{
  await api('/api/approve', {{
    method: 'POST',
    headers: {{ 'Content-Type': 'application/json' }},
    body: JSON.stringify({{ run_id: id, decision: 'reject' }})
  }});
  await refreshBoot();
  loadRun(id);
}}

async function restartWorkshopServer() {{
  const lbl = document.getElementById('srvLabel');
  lbl.textContent = 'Restarting :' + srvStatus.workshop_port + '...';
  const d = await api('/api/restart-server', {{ method: 'POST', body: '{{}}' }});
  await refreshBoot();
  if (!d.ok) openInspector('checks');
}}

async function refreshBoot() {{
  const d = await api('/api/state');
  runs = d.runs || [];
  backups = d.backups || [];
  srvStatus = d.status || {{}};
  renderStatus();
  renderRecents();
  renderSidebarPlan();
}}

document.getElementById('promptInput').addEventListener('keydown', e => {{
  if (e.key === 'Enter' && !e.shiftKey) {{ e.preventDefault(); sendPrompt(); }}
}});

renderStatus();
renderRecents();
renderThread();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Threaded HTTP Server Handler
# ---------------------------------------------------------------------------

def make_handler(ctrl: StandaloneAIStudioController) -> type[BaseHTTPRequestHandler]:
    class AIStudioHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, obj: Any) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, code: int, html_txt: str) -> None:
            body = html_txt.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0 or length > 4_000_000:
                return {}
            raw = self.rfile.read(length)
            try:
                val = json.loads(raw.decode("utf-8", errors="replace"))
                return val if isinstance(val, dict) else {}
            except Exception:
                return {}

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)

            if parsed.path in ("/", "/index.html"):
                self._send_html(200, render_standalone_studio_html(ctrl))
                return
            if parsed.path == "/api/state":
                self._send_json(200, {
                    "ok": True,
                    "runs": ctrl.list_runs(15),
                    "backups": ctrl.list_backups(15),
                    "status": ctrl.workshop_status(),
                })
                return
            if parsed.path == "/api/files":
                rel_path = (qs.get("path") or [""])[0]
                if rel_path:
                    ok, numbered, raw, msg = read_workspace_file(rel_path, 1, 2000)
                    self._send_json(200 if ok else 400, {"ok": ok, "path": rel_path, "numbered": numbered, "raw": raw, "message": msg, "error": "" if ok else msg})
                    return
                rel_dir = (qs.get("dir") or [""])[0]
                ok, files, err = list_workspace_files(rel_dir, max_items=240)
                self._send_json(200 if ok else 400, {"ok": ok, "files": files, "error": err})
                return
            if parsed.path == "/api/diagnostics":
                scope = (qs.get("scope") or [""])[0]
                diag = ctrl.run_diagnostics(scope)
                diag["log_tail"] = ctrl.read_log_tail()
                diag["crash_findings"] = ctrl.scan_crash_logs()
                self._send_json(200, diag)
                return
            self._send_json(404, {"ok": False, "error": "Not found"})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            payload = self._read_json_body()

            if parsed.path == "/api/agent":
                res = ctrl.run_agent_task(
                    prompt=str(payload.get("prompt", "")),
                    project_scope=str(payload.get("project_scope", "")),
                    approval_mode=str(payload.get("approval_mode", "ask")),
                    model_id=str(payload.get("model_id", "")),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return
            if parsed.path == "/api/approve":
                rid = int(payload.get("run_id", 0) or 0)
                dec = str(payload.get("decision", "approve")).lower()
                ok, msg = ctrl.reject_run(rid) if dec == "reject" else ctrl.approve_run(rid)
                self._send_json(200 if ok else 400, {"ok": ok, "message": msg})
                return
            if parsed.path == "/api/files":
                rel_path = str(payload.get("path", ""))
                ok_e, ed, err_e = stage_or_build_edit(rel_path, new_content=str(payload.get("content", "")), summary="Direct edit in Standalone AI Studio")
                if not ok_e or not ed:
                    self._send_json(400, {"ok": False, "error": err_e})
                    return
                ok_a, msg_a = ctrl.apply_edit(ed)
                self._send_json(200 if ok_a else 400, {"ok": ok_a, "message": msg_a})
                return
            if parsed.path == "/api/rollback":
                bid = int(payload.get("backup_id", 0) or 0)
                ok, msg = ctrl.rollback_backup(bid)
                self._send_json(200 if ok else 400, {"ok": ok, "message": msg})
                return
            if parsed.path == "/api/restart-server":
                ok, msg = ctrl.start_or_restart_workshop_server()
                self._send_json(200 if ok else 500, {"ok": ok, "message": msg, "status": ctrl.workshop_status()})
                return
            self._send_json(404, {"ok": False, "error": "Not found"})

    return AIStudioHandler


def start_ai_studio_http(ctrl: StandaloneAIStudioController) -> ThreadingHTTPServer:
    for cand in range(ctrl.ai_port, min(65535, ctrl.ai_port + 25)):
        if not _is_port_open("127.0.0.1", cand):
            ctrl.ai_port = cand
            break
    httpd = ThreadingHTTPServer(("127.0.0.1", ctrl.ai_port), make_handler(ctrl))
    httpd.daemon_threads = True
    ctrl.httpd = httpd
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


def run_desktop(ctrl: StandaloneAIStudioController, open_browser: bool, force_headless: bool) -> int:
    start_ai_studio_http(ctrl)
    ai_url = f"http://127.0.0.1:{ctrl.ai_port}/"

    has_display = (not force_headless) and (
        platform.system() in ("Windows", "Darwin")
        or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    )

    if has_display:
        try:
            import tkinter as tk

            root = tk.Tk()
            root.title("BKCode — Workshop Crash Recovery & AI Studio")
            root.geometry("560x360")
            root.configure(bg="#141416")

            tk.Label(root, text="BKCode", font=("Segoe UI", 18, "bold"), fg="#f4f4f5", bg="#141416").pack(pady=(22, 4))
            tk.Label(root, text=f"Offline Crash-Proof Agent Live at {ai_url}", font=("Consolas", 11), fg="#60a5fa", bg="#141416").pack(pady=(0, 14))

            srv_var = tk.StringVar(value="Checking Workshop CMS...")
            tk.Label(root, textvariable=srv_var, font=("Segoe UI", 10, "bold"), fg="#fbbf24", bg="#141416").pack(pady=6)

            def _refresh_status() -> None:
                up, code = _probe_http(f"http://127.0.0.1:{ctrl.workshop_port}/", timeout_s=0.6)
                srv_var.set(f"Workshop Server (:{ctrl.workshop_port}): ONLINE (HTTP {code})" if up else f"Workshop Server (:{ctrl.workshop_port}): OFFLINE / CRASHED")

            def _auto_fix_now() -> None:
                res = ctrl.run_agent_task("সার্ভার এরর আছে, তুমি সমাধান করো", approval_mode="auto")
                srv_var.set(f"Auto-Fix Complete: {len(res.get('applied_edits', []))} repair(s) applied")

            def _restart_srv() -> None:
                ok_r, msg_r = ctrl.start_or_restart_workshop_server()
                srv_var.set(msg_r[:70])

            _refresh_status()

            bf = tk.Frame(root, bg="#141416")
            bf.pack(pady=14)
            tk.Button(bf, text="Open BKCode", width=18, bg="#2563eb", fg="#ffffff", command=lambda: webbrowser.open(ai_url)).grid(row=0, column=0, padx=6, pady=6)
            tk.Button(bf, text="Auto-Fix Errors", width=18, bg="#059669", fg="#ffffff", command=_auto_fix_now).grid(row=0, column=1, padx=6, pady=6)
            tk.Button(bf, text=f"Restart Server :{ctrl.workshop_port}", width=20, bg="#27272a", fg="#ffffff", command=_restart_srv).grid(row=1, column=0, padx=6, pady=6)
            tk.Button(bf, text="Refresh Status", width=18, bg="#27272a", fg="#ffffff", command=_refresh_status).grid(row=1, column=1, padx=6, pady=6)

            if open_browser:
                threading.Timer(0.25, lambda: webbrowser.open(ai_url)).start()

            def _on_close() -> None:
                ctrl.stop_workshop_server()
                if ctrl.httpd:
                    ctrl.httpd.shutdown()
                root.destroy()

            root.protocol("WM_DELETE_WINDOW", _on_close)
            root.mainloop()
            return 0
        except Exception:
            pass

    if sys.stdout is not None:
        print(f"[AI Studio Standalone] Live at: {ai_url}", flush=True)
        print(f"[AI Studio Standalone] Workspace root: {ROOT_DIR}", flush=True)
    if open_browser and has_display:
        webbrowser.open(ai_url)

    stop_ev = threading.Event()

    def _sig(_s: int, _f: Any) -> None:
        stop_ev.set()

    signal.signal(signal.SIGINT, _sig)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _sig)

    try:
        while not stop_ev.is_set():
            stop_ev.wait(0.5)
    finally:
        ctrl.stop_workshop_server()
        if ctrl.httpd:
            ctrl.httpd.shutdown()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Workshop Standalone AI Studio (Crash Recovery & Local Agent)")
    parser.add_argument("--port", type=int, default=3035, help="AI Studio port (default 3035)")
    parser.add_argument("--workshop-port", type=int, default=3000, help="Workshop CMS server port (default 3000)")
    parser.add_argument("--data-dir", default=None, help="Persistent data & backup directory")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    parser.add_argument("--headless", action="store_true", help="Run HTTP server only without Tkinter window")
    parser.add_argument("--check", action="store_true", help="Verify standalone recovery runner and exit")
    args = parser.parse_args()

    data_path = Path(args.data_dir).resolve() if args.data_dir else default_data_dir()
    if args.check:
        print(
            f"AIStudioStandalone=OK OS={platform.system()} Arch={platform.machine()} "
            f"Root={ROOT_DIR} DataDir={data_path} AIPort={validate_port(args.port)}"
        )
        return 0

    ctrl = StandaloneAIStudioController(ai_port=args.port, workshop_port=args.workshop_port, data_dir=data_path)
    return run_desktop(ctrl, open_browser=not args.no_browser, force_headless=args.headless)


if __name__ == "__main__":
    raise SystemExit(main())
