"""Project-local Ollama runtime and persistent model-store helpers."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

BKCODE_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BKCODE_DIR.parent
OLLAMA_DIR = BKCODE_DIR / ".tools" / "ollama"
MODEL_DIR = BKCODE_DIR / ".models" / "ollama"
STATE_DIR = BKCODE_DIR / ".state" / "ollama"
DEFAULT_HOST = "127.0.0.1:11435"
DEFAULT_URL = f"http://{DEFAULT_HOST}"
FALLBACK_URL = "http://127.0.0.1:11434"
MODEL_TAG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,95}(?::[A-Za-z0-9][A-Za-z0-9._-]{0,63})?$")


def ollama_binary() -> str:
    for candidate in (OLLAMA_DIR / "ollama.exe", OLLAMA_DIR / "ollama"):
        if candidate.is_file():
            return str(candidate)
    for candidate in OLLAMA_DIR.glob("**/ollama.exe"):
        if candidate.is_file():
            return str(candidate)
    return shutil.which("ollama") or ""


def ollama_env() -> dict[str, str]:
    profile_dir = STATE_DIR / "profile"
    local_app_data = STATE_DIR / "localappdata"
    profile_dir.mkdir(parents=True, exist_ok=True)
    local_app_data.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["OLLAMA_MODELS"] = str(MODEL_DIR)
    env["OLLAMA_HOST"] = DEFAULT_HOST
    # Ollama creates its registry signing key in the current user's home folder.
    # Keep that state with BK Code so project-local installs do not need to write
    # to a machine-wide or unrelated user profile.
    env["USERPROFILE"] = str(profile_dir)
    env["HOME"] = str(profile_dir)
    env["LOCALAPPDATA"] = str(local_app_data)
    env.setdefault("OLLAMA_KEEP_ALIVE", "5m")
    return env


def _request_json(path: str, method: str = "GET", payload: dict[str, Any] | None = None, timeout: float = 2.0, base_url: str = DEFAULT_URL) -> tuple[bool, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=data,
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, json.loads(resp.read().decode("utf-8", errors="replace"))
    except (OSError, ValueError, urllib.error.URLError, urllib.error.HTTPError) as exc:
        return False, str(exc)


def active_ollama_url() -> str:
    for cand in (DEFAULT_URL, FALLBACK_URL):
        ok, _ = _request_json("/api/tags", timeout=0.5, base_url=cand)
        if ok:
            return cand
    return DEFAULT_URL


def start_runtime(wait_seconds: float = 12.0) -> tuple[bool, str]:
    """Start the bundled runtime on loopback and persist models inside BK Code."""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    ok, _ = _request_json("/api/tags", timeout=0.5)
    if ok:
        return True, DEFAULT_URL
    binary = ollama_binary()
    if not binary:
        return False, "Ollama is not installed. Download the project-local runtime from the Models tab."
    log_path = STATE_DIR / "ollama.log"
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    try:
        with log_path.open("ab") as log_handle:
            subprocess.Popen(
                [binary, "serve"],
                cwd=str(OLLAMA_DIR if str(Path(binary).parent).startswith(str(OLLAMA_DIR)) else BKCODE_DIR),
                env=ollama_env(),
                stdin=subprocess.DEVNULL,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                close_fds=True,
                creationflags=flags,
            )
    except OSError as exc:
        return False, f"Could not start project-local Ollama: {exc}"
    deadline = time.monotonic() + max(1.0, wait_seconds)
    while time.monotonic() < deadline:
        ok, _ = _request_json("/api/tags", timeout=0.8)
        if ok:
            return True, DEFAULT_URL
        time.sleep(0.35)
    return False, f"Ollama did not become ready at {DEFAULT_URL}; see {log_path}."


def local_models() -> list[str]:
    ok, data = _request_json("/api/tags")
    if not ok or not isinstance(data, dict):
        return []
    return sorted(str(m.get("name")) for m in data.get("models", []) if isinstance(m, dict) and m.get("name"))


def start_model_pull(tag: str) -> tuple[bool, str]:
    clean = str(tag or "").strip()
    if not MODEL_TAG_RE.fullmatch(clean):
        return False, "Invalid Ollama model tag. Use a registry model name such as qwen3.6:27b."
    ready, detail = start_runtime()
    if not ready:
        return False, detail
    binary = ollama_binary()
    if not binary:
        ok, data = _request_json("/api/pull", method="POST", payload={"name": clean, "stream": False}, timeout=1800)
        if ok:
            return True, f"Model {clean} installed in {MODEL_DIR}."
        return False, str(data)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", clean)
    log_path = STATE_DIR / f"pull-{safe_name}.log"
    status_path = STATE_DIR / f"pull-{safe_name}.json"
    if clean in local_models():
        return True, f"Model {clean} is already installed in {MODEL_DIR}."
    try:
        with log_path.open("ab") as log_handle:
            proc = subprocess.Popen(
                [binary, "pull", clean],
                cwd=str(OLLAMA_DIR),
                env=ollama_env(),
                stdin=subprocess.DEVNULL,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                close_fds=True,
                creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)) if os.name == "nt" else 0,
            )
        status_path.write_text(json.dumps({"model": clean, "pid": proc.pid, "log": str(log_path), "started_at": time.time()}), encoding="utf-8")
    except OSError as exc:
        return False, f"Could not start model download: {exc}"
    return True, f"Download started for {clean}; model files will be stored in {MODEL_DIR}. Progress log: {log_path}."


def qwen_catalog(installed: set[str] | None = None) -> list[dict[str, Any]]:
    """Current large/small Qwen Ollama tags; Ollama accepts any registry tag too."""
    installed = installed or set()
    rows = [
        ("qwen3.6:latest", "Qwen3.6 Latest · 35B", "23 GB", "32 GB+ RAM recommended", "Qwen3.6:latest"),
        ("qwen3.6:27b", "Qwen3.6 27B", "18–19 GB", "24 GB+ RAM recommended", "Qwen3.6:27b"),
        ("qwen3.6:35b", "Qwen3.6 35B", "23 GB", "32 GB+ RAM recommended", "Qwen3.6:35b"),
        ("qwen3.5:9b", "Qwen3.5 9B", "7–8 GB", "16 GB+ RAM recommended", "Qwen3.5:9b"),
        ("qwen3.5:27b", "Qwen3.5 27B", "17–20 GB", "24 GB+ RAM recommended", "Qwen3.5:27b"),
        ("qwen3.5:35b", "Qwen3.5 35B", "22 GB", "32 GB+ RAM recommended", "Qwen3.5:35b"),
        ("qwen3.5:122b", "Qwen3.5 122B", "81 GB", "96 GB+ RAM recommended", "Qwen3.5:122b"),
        ("qwen3-coder:30b", "Qwen3-Coder 30B · Coding", "19 GB", "24 GB+ RAM recommended", "qwen3-coder:30b"),
        ("qwen3-coder:480b", "Qwen3-Coder 480B · Cloud/Server", "290 GB", "250 GB+ unified memory; server class", "qwen3-coder:480b"),
    ]
    return [{
        "id": tag, "name": name, "family": "Alibaba Qwen · Ollama", "backend": "ollama",
        "category": "coding", "params": name.split("·")[0].strip(), "ram_gb": ram,
        "license": "Open weights · check upstream license", "languages": "Multilingual, code, tools",
        "summary": f"{size}; model download is optional and stays under {MODEL_DIR}.",
        "ollama_tag": tag, "gguf_url": "", "installed": tag in installed,
        "runtime_ready": tag in installed,
    } for tag, name, size, ram, _ in rows]
