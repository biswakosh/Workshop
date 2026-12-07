"""
Workshop Offline Open-Source AI Studio Engine (`ws_includes/ai_studio.py`).

Provides a 100% offline-capable, multi-backend Python AI orchestrator integrating
major open-source AI ecosystems without paid cloud API keys:
- Ollama local server (`127.0.0.1:11434`)
- llama.cpp / OpenAI-compatible local servers (LM Studio, Jan, LocalAI, vLLM, KoboldCpp)
- Local GGUF model files inside `ws-content/ai-models/` (`llama-cpp-python` / `llama-server`)
- HuggingFace `transformers` / `onnxruntime` offline mode (`local_files_only=True`)
- Zero-dependency pure-Python `Workshop-Offline-Core` (BM25 site/code RAG + synthesis)
"""

from __future__ import annotations

import importlib.util
import ipaddress
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import ws_config

BKCODE_RUNTIME_DIR = Path(__file__).resolve().parents[1] / "BK Code"
if str(BKCODE_RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(BKCODE_RUNTIME_DIR))
from bkcode_runtime.ollama_manager import (
    DEFAULT_URL as BKCODE_OLLAMA_URL,
    active_ollama_url as bkcode_active_ollama_url,
    ollama_binary as bkcode_ollama_binary,
    qwen_catalog as bkcode_qwen_catalog,
    start_model_pull as bkcode_start_model_pull,
    start_runtime as bkcode_start_ollama,
)
from bkcode_runtime.providers import (
    PROVIDERS as BKCODE_PROVIDERS,
    cloud_catalog as bkcode_cloud_catalog,
    first_configured_provider,
    provider_key_status,
)
from bkcode_runtime.autonomous_engine import (
    get_bkcode_settings,
    install_rea_runtime,
    save_bkcode_settings,
)
from bkcode_runtime.openhands_adapter import venv_python_path

from ws_includes.db import get_option, update_option, wsdb
from ws_includes.formatting import now_iso, slugify

MODEL_NAME_RE = re.compile(r"^[a-zA-Z0-9._:/-]{2,200}$")
GGUF_NAME_RE = re.compile(r"^[a-zA-Z0-9._-]{3,120}\.gguf$", re.IGNORECASE)
ALLOWED_ENGINE_HOSTS = {"127.0.0.1", "localhost", "::1"}
ALLOWED_DOWNLOAD_HOSTS = {
    "huggingface.co",
    "cdn-lfs.huggingface.co",
    "cdn-lfs-us-1.huggingface.co",
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
}

DEFAULT_AI_SETTINGS: dict[str, Any] = {
    "default_backend": "auto",
    "default_model": "auto-hybrid",
    "ollama_url": BKCODE_OLLAMA_URL,
    "openai_local_url": "http://127.0.0.1:8080/v1",
    "offline_only": False,
    "cloud_enabled": True,
    "model_team_enabled": False,
    "model_team_members": [],
    "cloud_provider": "openrouter",
    "temperature": 0.4,
    "max_tokens": 2048,
    "system_prompt": (
        "You are BKCode Autonomous Engineer inside Workshop Studio, supporting both offline local "
        "runtimes and online cloud providers. Reply clearly in the user's language (Bengali or English)."
    ),
}

OPEN_SOURCE_MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "auto-hybrid",
        "name": "BKCode Auto Hybrid (Offline + Online)",
        "family": "BKCode Autonomous",
        "backend": "auto",
        "category": "instant",
        "params": "Hybrid Engine",
        "ram_gb": "0.1 GB+",
        "license": "GPL-2.0 / Built-in",
        "languages": "English, Bengali, Full-Stack Code",
        "summary": "Automatically uses local Ollama/OpenHands when offline, or online cloud LLMs when configured, with deterministic Python autonomous fallback.",
        "ollama_tag": "",
        "gguf_url": "",
    },
    {
        "id": "workshop-offline-core",
        "name": "Workshop Offline Core (Built-in Python)",
        "family": "Workshop Native",
        "backend": "offline_core",
        "category": "instant",
        "params": "Zero-Dependency",
        "ram_gb": "0.1 GB",
        "license": "GPL-2.0 / Built-in",
        "languages": "English, Bengali, Code",
        "summary": "Runs immediately offline in pure Python with BM25 site & public_html indexing plus code/content generation.",
        "ollama_tag": "",
        "gguf_url": "",
    },
    {
        "id": "qwen2.5:3b",
        "name": "Qwen 2.5 3B Instruct",
        "family": "Alibaba Qwen",
        "family_key": "qwen",
        "backend": "ollama",
        "category": "multilingual",
        "params": "3B",
        "ram_gb": "4 GB RAM",
        "license": "Apache 2.0",
        "languages": "Bengali, English, 29+ Languages",
        "summary": "Fast multilingual open-source model with strong Bengali & English understanding for laptops and desktops.",
        "ollama_tag": "qwen2.5:3b",
        "gguf_url": "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf",
    },
    {
        "id": "qwen2.5:7b",
        "name": "Qwen 2.5 7B Instruct",
        "family": "Alibaba Qwen",
        "backend": "ollama",
        "category": "multilingual",
        "params": "7B",
        "ram_gb": "8 GB RAM",
        "license": "Apache 2.0",
        "languages": "Bengali, English, Multilingual",
        "summary": "Balanced open-weight flagship for Bengali writing, reasoning, JSON extraction, and documentation.",
        "ollama_tag": "qwen2.5:7b",
        "gguf_url": "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen2.5-7b-instruct-q4_k_m.gguf",
    },
    {
        "id": "qwen2.5-coder:7b",
        "name": "Qwen 2.5 Coder 7B",
        "family": "Alibaba Qwen",
        "backend": "ollama",
        "category": "coding",
        "params": "7B",
        "ram_gb": "8 GB RAM",
        "license": "Apache 2.0",
        "languages": "Python, JS/TS, PHP, HTML/CSS, SQL",
        "summary": "Top open-source coding model for full-stack debugging, React/Vite components, and Python scripts.",
        "ollama_tag": "qwen2.5-coder:7b",
        "gguf_url": "https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/main/qwen2.5-coder-7b-instruct-q4_k_m.gguf",
    },
    {
        "id": "llama3.2:3b",
        "name": "Meta Llama 3.2 3B",
        "family": "Meta Llama",
        "backend": "ollama",
        "category": "general",
        "params": "3B",
        "ram_gb": "4 GB RAM",
        "license": "Llama 3.2 Community",
        "languages": "Multilingual + Reasoning",
        "summary": "Compact Meta Llama 3.2 model optimized for fast CPU/edge inference on Windows & Linux.",
        "ollama_tag": "llama3.2:3b",
        "gguf_url": "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf",
    },
    {
        "id": "llama3.1:8b",
        "name": "Meta Llama 3.1 8B",
        "family": "Meta Llama",
        "backend": "ollama",
        "category": "general",
        "params": "8B",
        "ram_gb": "8 GB RAM",
        "license": "Llama 3.1 Community",
        "languages": "English, Multilingual, Tool Use",
        "summary": "Industry-standard 8B open-weights model with 128K context window and reliable instruction following.",
        "ollama_tag": "llama3.1:8b",
        "gguf_url": "https://huggingface.co/bartowski/Meta-Llama-3.1-8B-Instruct-GGUF/resolve/main/Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf",
    },
    {
        "id": "deepseek-r1:8b",
        "name": "DeepSeek R1 Distill 8B",
        "family": "DeepSeek",
        "backend": "ollama",
        "category": "reasoning",
        "params": "8B",
        "ram_gb": "8 GB RAM",
        "license": "MIT",
        "languages": "Reasoning, Math, Code",
        "summary": "MIT-licensed open reasoning model with step-by-step problem solving and architecture planning.",
        "ollama_tag": "deepseek-r1:8b",
        "gguf_url": "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Llama-8B-GGUF/resolve/main/DeepSeek-R1-Distill-Llama-8B-Q4_K_M.gguf",
    },
    {
        "id": "deepseek-r1:1.5b",
        "name": "DeepSeek R1 Distill 1.5B",
        "family": "DeepSeek",
        "backend": "ollama",
        "category": "tiny",
        "params": "1.5B",
        "ram_gb": "2 GB RAM",
        "license": "MIT",
        "languages": "Lightweight CPU Reasoning",
        "summary": "Ultra-lightweight MIT reasoning model that runs smoothly even on CPU-only laptops.",
        "ollama_tag": "deepseek-r1:1.5b",
        "gguf_url": "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-1.5B-GGUF/resolve/main/DeepSeek-R1-Distill-Qwen-1.5B-Q4_K_M.gguf",
    },
    {
        "id": "gemma3:4b",
        "name": "Google Gemma 3 4B",
        "family": "Google Gemma",
        "backend": "ollama",
        "category": "multilingual",
        "params": "4B",
        "ram_gb": "5 GB RAM",
        "license": "Gemma Open Terms",
        "languages": "140+ Languages + Vision",
        "summary": "Open-weights multimodal & multilingual Gemma 3 model ideal for Bengali, docs, and vision tasks.",
        "ollama_tag": "gemma3:4b",
        "gguf_url": "https://huggingface.co/bartowski/google_gemma-3-4b-it-GGUF/resolve/main/google_gemma-3-4b-it-Q4_K_M.gguf",
    },
    {
        "id": "mistral:7b",
        "name": "Mistral 7B Instruct v0.3",
        "family": "Mistral AI",
        "backend": "ollama",
        "category": "general",
        "params": "7B",
        "ram_gb": "8 GB RAM",
        "license": "Apache 2.0",
        "languages": "English, Code, Function Calling",
        "summary": "Apache 2.0 general-purpose model known for concise structured prose and API schema generation.",
        "ollama_tag": "mistral:7b",
        "gguf_url": "https://huggingface.co/bartowski/Mistral-7B-Instruct-v0.3-GGUF/resolve/main/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf",
    },
    {
        "id": "phi4:14b",
        "name": "Microsoft Phi-4 14B",
        "family": "Microsoft Phi",
        "backend": "ollama",
        "category": "reasoning",
        "params": "14B",
        "ram_gb": "12 GB RAM",
        "license": "MIT",
        "languages": "STEM, Math, Logic, Code",
        "summary": "MIT-licensed high-accuracy reasoning model excelling at complex software logic and data synthesis.",
        "ollama_tag": "phi4:14b",
        "gguf_url": "https://huggingface.co/bartowski/phi-4-GGUF/resolve/main/phi-4-Q4_K_M.gguf",
    },
    {
        "id": "smollm2:1.7b",
        "name": "HuggingFace SmolLM2 1.7B",
        "family": "HuggingFace",
        "backend": "ollama",
        "category": "tiny",
        "params": "1.7B",
        "ram_gb": "2 GB RAM",
        "license": "Apache 2.0",
        "languages": "On-device CPU Text & Drafting",
        "summary": "Tiny Apache 2.0 model built specifically for fast offline execution on low-memory machines.",
        "ollama_tag": "smollm2:1.7b",
        "gguf_url": "https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF/resolve/main/smollm2-1.7b-instruct-q4_k_m.gguf",
    },
    {
        "id": "llava:7b",
        "name": "LLaVA 1.6 7B (Vision)",
        "family": "LLaVA Open Vision",
        "backend": "ollama",
        "category": "vision",
        "params": "7B",
        "ram_gb": "8 GB RAM",
        "license": "Apache 2.0",
        "languages": "Image + Text Understanding",
        "summary": "Open-source multimodal vision-language model for inspecting UI screenshots and diagrams offline.",
        "ollama_tag": "llava:7b",
        "gguf_url": "",
    },
    {
        "id": "nomic-embed-text",
        "name": "Nomic Embed Text v1.5",
        "family": "Nomic AI",
        "backend": "ollama",
        "category": "embeddings",
        "params": "137M",
        "ram_gb": "0.5 GB RAM",
        "license": "Apache 2.0",
        "languages": "Semantic Search & RAG",
        "summary": "Open-source vector embedding model for indexing CMS articles, PDFs, and project documentation offline.",
        "ollama_tag": "nomic-embed-text",
        "gguf_url": "",
    },
]

_TABLES_READY = False


def ai_models_dir() -> Path:
    d = (ws_config.WS_CONTENT_DIR / "ai-models").resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ensure_tables() -> None:
    global _TABLES_READY
    if _TABLES_READY:
        return
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {p}ai_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            model_id TEXT NOT NULL DEFAULT 'workshop-offline-core',
            backend TEXT NOT NULL DEFAULT 'auto',
            user_id INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    wsdb.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {p}ai_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            model_used TEXT NOT NULL DEFAULT '',
            backend_used TEXT NOT NULL DEFAULT '',
            tokens_est INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )
    _TABLES_READY = True


def validate_local_engine_url(raw_url: str, default_url: str) -> tuple[bool, str]:
    val = str(raw_url or "").strip().rstrip("/")
    if not val:
        return True, default_url
    try:
        parsed = urlparse(val)
    except Exception:
        return False, "Invalid local engine URL."
    if parsed.scheme not in ("http", "https"):
        return False, "Engine URL must use http:// or https://."
    host = (parsed.hostname or "").lower().strip("[]")
    if host not in ALLOWED_ENGINE_HOSTS:
        return False, "For security, local AI engine URLs are restricted to localhost / 127.0.0.1."
    if parsed.port is not None and not (1 <= int(parsed.port) <= 65535):
        return False, "Engine port must be between 1 and 65535."
    return True, val


def get_ai_settings() -> dict[str, Any]:
    raw = get_option("ws_ai_studio_settings", DEFAULT_AI_SETTINGS)
    cfg = dict(DEFAULT_AI_SETTINGS)
    if isinstance(raw, dict):
        cfg.update(raw)
    ok_ol, ol_url = validate_local_engine_url(str(cfg.get("ollama_url", "")), DEFAULT_AI_SETTINGS["ollama_url"])
    cfg["ollama_url"] = ol_url if ok_ol else DEFAULT_AI_SETTINGS["ollama_url"]
    ok_oa, oa_url = validate_local_engine_url(str(cfg.get("openai_local_url", "")), DEFAULT_AI_SETTINGS["openai_local_url"])
    cfg["openai_local_url"] = oa_url if ok_oa else DEFAULT_AI_SETTINGS["openai_local_url"]
    return cfg


def save_ai_settings(form: dict[str, Any]) -> tuple[bool, str]:
    cur = get_ai_settings()
    ok_ol, ol_url = validate_local_engine_url(str(form.get("ollama_url", cur["ollama_url"])), DEFAULT_AI_SETTINGS["ollama_url"])
    if not ok_ol:
        return False, f"Ollama URL rejected: {ol_url}"
    ok_oa, oa_url = validate_local_engine_url(str(form.get("openai_local_url", cur["openai_local_url"])), DEFAULT_AI_SETTINGS["openai_local_url"])
    if not ok_oa:
        return False, f"Local OpenAI-compatible URL rejected: {oa_url}"

    backend = str(form.get("default_backend", cur["default_backend"]) or "auto").strip()
    valid_cloud_backends = {str(p["id"]) for p in BKCODE_PROVIDERS} | {"openai"}
    if backend not in ({"auto", "ollama", "openai_local", "llama_cpp", "transformers", "offline_core"} | valid_cloud_backends):
        backend = "auto"

    model_id = str(form.get("default_model", cur["default_model"]) or "workshop-offline-core").strip()
    if not MODEL_NAME_RE.fullmatch(model_id):
        model_id = "workshop-offline-core"

    try:
        temp = float(form.get("temperature", cur["temperature"]))
        temp = max(0.0, min(1.5, temp))
    except Exception:
        temp = 0.4

    try:
        max_tok = int(form.get("max_tokens", cur["max_tokens"]))
        max_tok = max(64, min(8192, max_tok))
    except Exception:
        max_tok = 1024

    sys_prompt = str(form.get("system_prompt", cur["system_prompt"]) or DEFAULT_AI_SETTINGS["system_prompt"]).strip()[:2000]
    offline_only = bool(form.get("offline_only")) if ("offline_only_present" in form or "offline_only" in form) else bool(cur.get("offline_only", True))
    cloud_enabled = bool(form.get("cloud_enabled")) if ("cloud_enabled_present" in form or "cloud_enabled" in form) else bool(cur.get("cloud_enabled", False))
    team_enabled = bool(form.get("model_team_enabled")) if ("model_team_enabled_present" in form or "model_team_enabled" in form) else bool(cur.get("model_team_enabled", False))
    raw_team = form.get("model_team_members", [] if "model_team_members_present" in form else cur.get("model_team_members", []))
    if isinstance(raw_team, str):
        raw_team = [raw_team]
    team_members: list[str] = []
    for member in raw_team if isinstance(raw_team, (list, tuple)) else []:
        mid = str(member or "").strip()
        if MODEL_NAME_RE.fullmatch(mid) and mid not in team_members:
            team_members.append(mid)
        if len(team_members) >= 2:
            break

    updated = {
        "default_backend": backend,
        "default_model": model_id,
        "ollama_url": ol_url,
        "openai_local_url": oa_url,
        "offline_only": offline_only,
        "cloud_enabled": cloud_enabled,
        "model_team_enabled": team_enabled,
        "model_team_members": team_members,
        "cloud_provider": "openrouter",
        "temperature": round(temp, 2),
        "max_tokens": max_tok,
        "system_prompt": sys_prompt,
    }
    update_option("ws_ai_studio_settings", updated)
    return True, "Saved Offline AI Studio engine & model configuration."


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: float = 1.5,
) -> tuple[bool, int, dict[str, Any] | list[Any] | str]:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().strip("[]")
    if parsed.scheme not in ("http", "https") or host not in ALLOWED_ENGINE_HOSTS:
        return False, 400, "Only localhost/127.0.0.1 local AI engine endpoints are permitted."
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json", "User-Agent": "Workshop-AI-Studio/1.0"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return True, int(resp.status), json.loads(raw)
            except Exception:
                return True, int(resp.status), raw
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return False, int(exc.code), body
    except Exception as exc:
        return False, 0, str(exc)


def list_local_gguf_models() -> list[dict[str, Any]]:
    base = ai_models_dir()
    items: list[dict[str, Any]] = []
    for p in sorted(base.glob("*.gguf")):
        if p.is_file():
            sz_mb = round(p.stat().st_size / (1024 * 1024), 1)
            items.append({
                "name": p.name,
                "id": f"gguf:{p.name}",
                "path": f"ws-content/ai-models/{p.name}",
                "size_mb": sz_mb,
            })
    return items


def _pkg_available(pkg: str) -> bool:
    try:
        __import__(pkg)
        return True
    except Exception:
        return False


def detect_ai_engines(probe_network: bool = True) -> dict[str, Any]:
    cfg = get_ai_settings()
    ollama_bin = bkcode_ollama_binary()
    llama_server_bin = shutil.which("llama-server") or shutil.which("llama-cli") or ""
    has_llama_cpp_py = _pkg_available("llama_cpp")
    has_transformers = _pkg_available("transformers")
    has_torch = _pkg_available("torch")
    has_onnx = _pkg_available("onnxruntime")

    ollama_online = False
    ollama_models: list[str] = []
    if probe_network and cfg["ollama_url"].rstrip("/") == BKCODE_OLLAMA_URL and ollama_bin:
        bkcode_start_ollama(wait_seconds=3.0)
    if probe_network:
        probe_ol_url = cfg["ollama_url"]
        ok, _, data = _http_json(f"{probe_ol_url}/api/tags", timeout=0.8)
        if not ok:
            alt_url = bkcode_active_ollama_url()
            if alt_url != probe_ol_url:
                ok, _, data = _http_json(f"{alt_url}/api/tags", timeout=0.8)
        if ok and isinstance(data, dict):
            ollama_online = True
            for m in data.get("models", []):
                if isinstance(m, dict) and m.get("name"):
                    ollama_models.append(str(m["name"]))

    openai_local_online = False
    openai_local_models: list[str] = []
    if probe_network:
        base_oa = cfg["openai_local_url"].rstrip("/")
        models_url = f"{base_oa}/models" if base_oa.endswith("/v1") else f"{base_oa}/v1/models"
        ok, _, data = _http_json(models_url, timeout=0.8)
        if ok and isinstance(data, dict):
            openai_local_online = True
            for m in data.get("data", []):
                if isinstance(m, dict) and m.get("id"):
                    openai_local_models.append(str(m["id"]))

    gguf_files = list_local_gguf_models()
    bkcode_dir = Path(__file__).resolve().parents[1] / "BK Code"
    has_oh_pkg = False
    try:
        has_oh_pkg = bool(importlib.util.find_spec("openhands") and importlib.util.find_spec("openhands.sdk"))
    except Exception:
        has_oh_pkg = False
    openhands_available = bool(
        has_oh_pkg
        or venv_python_path() is not None
        or (bkcode_dir / ".venv" / "Lib" / "site-packages" / "openhands" / "sdk" / "__init__.py").is_file()
        or any((bkcode_dir / ".venv" / "lib").glob("python*/site-packages/openhands/sdk/__init__.py"))
    )
    try:
        from bkcode_runtime.rea_bridge import rea_status

        rea_info = rea_status()
    except Exception:
        rea_info = {"available": False, "node": "", "version": ""}

    online_provider = first_configured_provider()
    bk_cfg = get_bkcode_settings()

    return {
        "offline_core": {
            "label": "BKCode Autonomous Core (Offline + Online)",
            "available": True,
            "online": True,
            "models": ["auto-hybrid", "workshop-offline-core"],
            "note": f"Mode: {'Strict Offline' if cfg.get('offline_only') else 'Hybrid (Offline + Online)'} · Max turns: {bk_cfg.get('max_agent_turns', 12)}",
        },
        "ollama": {
            "label": "Ollama Local Runtime",
            "available": bool(ollama_bin or ollama_online),
            "online": ollama_online,
            "binary": ollama_bin or "Not in PATH",
            "url": cfg["ollama_url"],
            "models": ollama_models,
        },
        "openai_local": {
            "label": "llama.cpp / LM Studio / LocalAI / vLLM",
            "available": bool(llama_server_bin or openai_local_online),
            "online": openai_local_online,
            "binary": llama_server_bin or "Local HTTP Server",
            "url": cfg["openai_local_url"],
            "models": openai_local_models,
        },
        "llama_cpp_python": {
            "label": "Python GGUF (llama-cpp-python)",
            "available": has_llama_cpp_py,
            "online": has_llama_cpp_py and bool(gguf_files),
            "models": [g["id"] for g in gguf_files],
        },
        "transformers": {
            "label": "HuggingFace Transformers / ONNX",
            "available": has_transformers or has_onnx,
            "online": (has_transformers and has_torch) or has_onnx,
            "torch": has_torch,
            "onnxruntime": has_onnx,
        },
        "openhands": {
            "label": "OpenHands Agent SDK",
            "available": openhands_available,
            "online": openhands_available,
            "note": "Model reasoning via OpenHands; Workshop tools retain file approval and path safeguards.",
        },
        "rea": {
            "label": "REA Reverse Engineering",
            "available": bool(rea_info.get("available")),
            "online": bool(rea_info.get("available")),
            "note": f"REA {rea_info.get('version') or 'not installed'} · scoped JS/Electron and artifact analysis",
        },
        "cloud_online": {
            "label": "Cloud API Providers (Online Mode)",
            "available": bool(online_provider),
            "online": bool(online_provider and cfg.get("cloud_enabled") and not cfg.get("offline_only")),
            "note": f"Configured: {online_provider[0]}/{online_provider[1]}" if online_provider else "No cloud API key set in server env (offline mode active)",
        },
        "gguf_files": gguf_files,
    }


def list_available_models(probe_network: bool = True) -> list[dict[str, Any]]:
    engines = detect_ai_engines(probe_network=probe_network)
    cfg = get_ai_settings()
    installed_ollama = set(engines["ollama"]["models"])
    installed_oa = set(engines["openai_local"]["models"])
    installed_gguf = {g["id"]: g for g in engines["gguf_files"]}

    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    for m in OPEN_SOURCE_MODEL_CATALOG:
        item = dict(m)
        mid = item["id"]
        seen.add(mid)
        if mid in ("auto-hybrid", "workshop-offline-core"):
            item["installed"] = True
            item["runtime_ready"] = True
        elif item.get("ollama_tag") in installed_ollama or mid in installed_ollama:
            item["installed"] = True
            item["runtime_ready"] = True
        elif mid in installed_oa:
            item["installed"] = True
            item["runtime_ready"] = True
        else:
            item["installed"] = False
            item["runtime_ready"] = False
        out.append(item)

    for item in bkcode_qwen_catalog(installed_ollama):
        if item["id"] not in seen:
            seen.add(item["id"])
            out.append(item)

    if not cfg.get("offline_only") and cfg.get("cloud_enabled"):
        configured_flagship = [
            ("anthropic/claude-sonnet-4-20250514", "Claude Sonnet 4", "Anthropic Claude", "anthropic", "ANTHROPIC_API_KEY"),
            ("openai_api/gpt-4o", "GPT-4o (ChatGPT)", "OpenAI Official", "openai_official", "OPENAI_API_KEY"),
            ("gemini/gemini-2.5-flash", "Gemini 2.5 Flash", "Google Gemini", "gemini", "GEMINI_API_KEY"),
            ("deepseek/deepseek-chat", "DeepSeek V3 Chat", "DeepSeek API", "deepseek", "DEEPSEEK_API_KEY"),
        ]
        for cid, cname, cfam, cback, cenv in configured_flagship:
            if cid not in seen and os.environ.get(cenv, "").strip():
                seen.add(cid)
                out.append({
                    "id": cid,
                    "name": cname,
                    "family": f"Cloud · {cfam}",
                    "backend": cback,
                    "category": "cloud-flagship",
                    "params": "Hosted",
                    "ram_gb": "Cloud",
                    "license": "Commercial API",
                    "languages": "English, Bengali, Full-Stack Code",
                    "summary": "Direct cloud API flagship authenticated via server environment key.",
                    "ollama_tag": "",
                    "gguf_url": "",
                    "installed": True,
                    "runtime_ready": True,
                })
        for cloud_model in bkcode_cloud_catalog():
            if not cloud_model.get("open_weight_hint"):
                continue
            model_id = str(cloud_model["id"])
            provider_id = str(cloud_model.get("provider_id") or "openrouter")
            full_id = f"{provider_id}/{model_id}"
            if full_id in seen:
                continue
            seen.add(full_id)
            out.append({
                "id": full_id,
                "name": str(cloud_model.get("name") or model_id),
                "family": f"Cloud · {cloud_model.get('provider_name', 'Provider')} · {cloud_model.get('provider', 'model')}",
                "backend": provider_id,
                "category": "cloud-open-weight",
                "params": str(cloud_model.get("context_length") or "Hosted"),
                "ram_gb": "Cloud",
                "license": str(cloud_model.get("license") or "Check upstream model license"),
                "languages": "Cloud hosted",
                "summary": "Hosted catalog entry; availability, pricing, and license depend on its provider.",
                "ollama_tag": "",
                "gguf_url": "",
                "installed": False,
                "runtime_ready": bool(os.environ.get(next((p["api_key_env"] for p in provider_key_status() if p["id"] == provider_id), ""))),
            })

    for om in sorted(installed_ollama):
        if om not in seen:
            seen.add(om)
            out.append({
                "id": om,
                "name": om,
                "family": "Ollama Local",
                "backend": "ollama",
                "category": "installed",
                "params": "Local",
                "ram_gb": "Local",
                "license": "Open Weights",
                "languages": "Local Model",
                "summary": "Installed locally in Ollama.",
                "ollama_tag": om,
                "gguf_url": "",
                "installed": True,
                "runtime_ready": True,
            })

    for oam in sorted(installed_oa):
        if oam not in seen:
            seen.add(oam)
            out.append({
                "id": oam,
                "name": oam,
                "family": "OpenAI-Local Server",
                "backend": "openai_local",
                "category": "installed",
                "params": "Local",
                "ram_gb": "Local",
                "license": "Open Weights",
                "languages": "Local Server",
                "summary": "Loaded on local llama.cpp / LM Studio / vLLM endpoint.",
                "ollama_tag": "",
                "gguf_url": "",
                "installed": True,
                "runtime_ready": True,
            })

    for gid, ginfo in installed_gguf.items():
        out.append({
            "id": gid,
            "name": f"GGUF: {ginfo['name']}",
            "family": "Local GGUF File",
            "backend": "llama_cpp",
            "category": "installed",
            "params": f"{ginfo['size_mb']} MB",
            "ram_gb": "Local File",
            "license": "Open Weights",
            "languages": "Offline GGUF",
            "summary": f"Stored offline at {ginfo['path']}.",
            "ollama_tag": "",
            "gguf_url": "",
            "installed": True,
            "runtime_ready": engines["llama_cpp_python"]["available"] or bool(shutil.which("llama-cli")),
        })

    return out


def pull_ollama_model(model_tag: str) -> tuple[bool, str]:
    tag = str(model_tag or "").strip()
    if not MODEL_NAME_RE.fullmatch(tag):
        return False, "Invalid Ollama model name."
    cfg = get_ai_settings()
    if cfg.get("offline_only"):
        return False, "Strict Offline Mode blocks model downloads. Temporarily turn it off, install the model, then turn it back on for offline use."
    if cfg["ollama_url"].rstrip("/") == BKCODE_OLLAMA_URL:
        return bkcode_start_model_pull(tag)

    # Preserve compatibility with an externally managed local Ollama server.
    ok, code, res = _http_json(
        f"{cfg['ollama_url']}/api/pull",
        method="POST",
        payload={"name": tag, "stream": False},
        timeout=1800.0,
    )
    if ok:
        return True, f"Ollama pulled '{tag}' successfully."
    return False, f"Could not pull '{tag}' from configured Ollama server ({code}): {res}"

def download_gguf_model(url: str, filename: str = "") -> tuple[bool, str]:
    cfg = get_ai_settings()
    if cfg.get("offline_only"):
        return False, "Strict Offline Mode is active. Uncheck 'Strict Offline Mode' in Engines & API when downloading a new GGUF file."
    raw_url = str(url or "").strip()
    parsed = urlparse(raw_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in ALLOWED_DOWNLOAD_HOSTS:
        return False, "GGUF downloads are restricted to HTTPS URLs from huggingface.co or github.com."

    cand_name = str(filename or Path(parsed.path).name or "").strip()
    if not GGUF_NAME_RE.fullmatch(cand_name):
        return False, "Target filename must match [a-zA-Z0-9._-]+.gguf."

    base_dir = ai_models_dir()
    dest = (base_dir / cand_name).resolve()
    if not str(dest).startswith(str(base_dir) + os.sep):
        return False, "Invalid GGUF destination path."

    tmp = (base_dir / f".{cand_name}.part").resolve()
    if not str(tmp).startswith(str(base_dir) + os.sep):
        return False, "Invalid temporary path."

    class _SafeHttpsRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            rp = urlparse(newurl)
            rhost = (rp.hostname or "").lower().strip("[]")
            if rp.scheme != "https" or not rhost:
                raise urllib.error.URLError("Blocked unsafe redirect target.")
            try:
                for info in socket.getaddrinfo(rhost, None):
                    ip_obj = ipaddress.ip_address(info[4][0].split("%")[0])
                    if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                        raise urllib.error.URLError("Blocked redirect to non-public IP.")
            except urllib.error.URLError:
                raise
            except Exception as exc:
                raise urllib.error.URLError(f"Redirect DNS check failed: {exc}")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    try:
        opener = urllib.request.build_opener(_SafeHttpsRedirect)
        req = urllib.request.Request(raw_url, headers={"User-Agent": "Workshop-AI-Studio/1.0"})
        with opener.open(req, timeout=60) as resp:
            with open(tmp, "wb") as fh:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    fh.write(chunk)
        tmp.replace(dest)
        sz_mb = round(dest.stat().st_size / (1024 * 1024), 1)
        return True, f"Downloaded offline GGUF model '{cand_name}' ({sz_mb} MB) to ws-content/ai-models/."
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        return False, f"GGUF download failed: {exc}"


def delete_gguf_model(filename: str) -> tuple[bool, str]:
    cand = str(filename or "").strip()
    if not GGUF_NAME_RE.fullmatch(cand):
        return False, "Invalid GGUF filename."
    base_dir = ai_models_dir()
    target = (base_dir / cand).resolve()
    if not str(target).startswith(str(base_dir) + os.sep) or not target.is_file():
        return False, "Model file not found."
    target.unlink(missing_ok=True)
    return True, f"Removed GGUF model '{cand}'."


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-zA-Z0-9_\u0980-\u09FF]{2,}", text.lower()) if t]


def _collect_local_knowledge_docs(max_docs: int = 80) -> list[dict[str, str]]:
    docs: list[dict[str, str]] = []
    p = ws_config.WS_TABLE_PREFIX
    try:
        rows = wsdb.query(
            f"SELECT ID, post_title, post_content, post_type, post_status FROM {p}posts "
            "WHERE post_status IN ('publish', 'draft') ORDER BY ID DESC LIMIT 40"
        )
        for r in rows:
            title = str(r.get("post_title") or "Untitled")
            body = re.sub(r"<[^>]+>", " ", str(r.get("post_content") or ""))
            body = re.sub(r"\s+", " ", body).strip()[:1200]
            if title or body:
                docs.append({
                    "source": f"CMS {r.get('post_type', 'post')} #{r.get('ID')}: {title}",
                    "text": f"{title}\n{body}",
                })
    except Exception:
        pass

    pub_dir = (ws_config.BASE_DIR / "public_html").resolve()
    if pub_dir.is_dir():
        allowed_exts = {".html", ".htm", ".md", ".txt", ".json", ".py", ".php", ".js", ".ts", ".tsx", ".css"}
        for proj in sorted(pub_dir.iterdir()):
            if len(docs) >= max_docs:
                break
            if not proj.is_dir() or proj.name.startswith("."):
                continue
            file_names: list[str] = []
            for f in sorted(proj.rglob("*")):
                if len(docs) >= max_docs:
                    break
                if any(part in ("node_modules", ".git", "dist", "__pycache__", ".venv") for part in f.parts):
                    continue
                if f.is_file() and f.suffix.lower() in allowed_exts and f.stat().st_size <= 64000:
                    rel = f.relative_to(pub_dir).as_posix()
                    file_names.append(rel)
                    try:
                        txt = f.read_text(encoding="utf-8", errors="ignore")[:1000]
                    except Exception:
                        txt = ""
                    docs.append({
                        "source": f"public_html/{rel}",
                        "text": f"{rel}\n{txt}",
                    })
                if len(file_names) >= 12:
                    break
            docs.append({
                "source": f"Project folder public_html/{proj.name}",
                "text": f"Project {proj.name} files: " + ", ".join(file_names[:20]),
            })
    return docs


def retrieve_site_context(query: str, top_k: int = 4) -> list[dict[str, Any]]:
    q_tokens = _tokenize(query)
    docs = _collect_local_knowledge_docs()
    if not docs or not q_tokens:
        return []

    doc_tfs: list[Counter[str]] = []
    df: Counter[str] = Counter()
    lengths: list[int] = []
    for d in docs:
        toks = _tokenize(d["text"])
        lengths.append(max(1, len(toks)))
        tf = Counter(toks)
        doc_tfs.append(tf)
        for k in tf:
            df[k] += 1

    avgdl = sum(lengths) / max(1, len(lengths))
    n_docs = len(docs)
    scored: list[tuple[float, dict[str, str]]] = []
    for idx, d in enumerate(docs):
        tf = doc_tfs[idx]
        dl = lengths[idx]
        score = 0.0
        for qt in q_tokens:
            if qt not in tf:
                continue
            idf = math.log(1.0 + (n_docs - df[qt] + 0.5) / (df[qt] + 0.5))
            freq = tf[qt]
            denom = freq + 1.5 * (1.0 - 0.75 + 0.75 * (dl / avgdl))
            score += idf * ((freq * 2.5) / max(0.01, denom))
        if score > 0:
            scored.append((score, d))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "source": item["source"],
            "score": round(sc, 3),
            "excerpt": item["text"][:320].strip(),
        }
        for sc, item in scored[:top_k]
    ]


def _is_bengali(text: str) -> bool:
    return bool(re.search(r"[\u0980-\u09FF]", text or ""))


def _offline_core_reply(
    prompt: str,
    context_hits: list[dict[str, Any]],
    history: list[dict[str, str]] | None = None,
) -> str:
    low = (prompt or "").lower()
    bn = _is_bengali(prompt)

    # 1. Code generation intents (HTML, Python, PHP, SQL, React/JS)
    if any(k in low for k in ("html", "landing", "website", "ওয়েবসাইট", "ওয়েবসাইট", "পেজ")) and any(
        k in low for k in ("create", "make", "build", "generate", "code", "তৈরি", "বানা", "কোড")
    ):
        title = "BiswaKosh Offline Starter"
        return (
            f"{'নিচে আপনার জন্য অফলাইন-রেডি HTML5 পেজ টেমপ্লেট তৈরি করা হলো (সরাসরি `Save to public_html` দিয়ে সেভ করতে পারবেন):' if bn else 'Here is a clean offline-ready HTML5 page template (save directly to `public_html`):'}\n\n"
            "```html\n"
            "<!DOCTYPE html>\n"
            "<html lang=\"bn\">\n"
            "<head>\n"
            "  <meta charset=\"UTF-8\" />\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
            f"  <title>{title}</title>\n"
            "  <style>\n"
            "    body { margin: 0; font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; }\n"
            "    .hero { max-width: 920px; margin: 0 auto; padding: 64px 24px; }\n"
            "    .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 24px; margin-top: 24px; }\n"
            "    .btn { display: inline-block; background: #0ea5e9; color: #fff; padding: 10px 18px; border-radius: 8px; text-decoration: none; font-weight: 600; }\n"
            "  </style>\n"
            "</head>\n"
            "<body>\n"
            "  <main class=\"hero\">\n"
            "    <h1>BiswaKosh Offline Web Platform</h1>\n"
            "    <p>Powered locally without external cloud dependencies.</p>\n"
            "    <a class=\"btn\" href=\"#features\">Get Started</a>\n"
            "    <section id=\"features\" class=\"card\">\n"
            "      <h2>Fast Local Execution</h2>\n"
            "      <p>Ready to host inside Workshop public_html or any custom domain.</p>\n"
            "    </section>\n"
            "  </main>\n"
            "</body>\n"
            "</html>\n"
            "```"
        )

    if any(k in low for k in ("python", "api", "endpoint", "পাইথন")) and any(
        k in low for k in ("code", "script", "build", "create", "তৈরি", "কোড", "এপিআই")
    ):
        return (
            f"{'নিচে একটি অফলাইন Python HTTP/JSON সার্ভিস টেমপ্লেট দেওয়া হলো:' if bn else 'Here is a zero-dependency Python JSON endpoint template:'}\n\n"
            "```python\n"
            "from http.server import BaseHTTPRequestHandler, HTTPServer\n"
            "import json\n\n"
            "class AppHandler(BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n"
            "        payload = json.dumps({'ok': True, 'service': 'Workshop Offline Python API'}).encode('utf-8')\n"
            "        self.send_response(200)\n"
            "        self.send_header('Content-Type', 'application/json; charset=utf-8')\n"
            "        self.end_headers()\n"
            "        self.wfile.write(payload)\n\n"
            "if __name__ == '__main__':\n"
            "    HTTPServer(('127.0.0.1', 8090), AppHandler).serve_forever()\n"
            "```\n"
        )

    if any(k in low for k in ("sql", "database", "table", "sqlite", "ডেটাবেস", "টেবিল")):
        return (
            f"{'নিচে SQLite-এর জন্য নিরাপদ parameterized টেবিল ও কুয়েরি উদাহরণ:' if bn else 'Here is a clean SQLite schema & parameterized query example:'}\n\n"
            "```sql\n"
            "CREATE TABLE IF NOT EXISTS knowledge_items (\n"
            "  id INTEGER PRIMARY KEY AUTOINCREMENT,\n"
            "  slug TEXT UNIQUE NOT NULL,\n"
            "  title TEXT NOT NULL,\n"
            "  content TEXT NOT NULL,\n"
            "  created_at TEXT NOT NULL\n"
            ");\n"
            "```\n"
        )

    # 2. If site/project context matched via BM25 RAG
    lines: list[str] = []
    if context_hits:
        if bn:
            lines.append("অফলাইন সাইট ইনডেক্স (`Workshop-Offline-Core`) থেকে আপনার প্রজেক্ট ও কনটেন্ট বিশ্লেষণ করে পাওয়া তথ্য:")
        else:
            lines.append("Matches retrieved offline from your local CMS & `public_html` projects (`Workshop-Offline-Core`):")
        for hit in context_hits:
            lines.append(f"- **{hit['source']}** (relevance {hit['score']}): {hit['excerpt']}")
        lines.append("")

    # 3. Model/Engine capabilities summary
    if any(k in low for k in ("model", "ollama", "gguf", "llama", "qwen", "deepseek", "মডেল", "ফ্রি", "অফলাইন")):
        if bn:
            lines.extend([
                "এই অফলাইন এআই স্টুডিওতে সব প্রধান ফ্রি ওপেন-সোর্স মডেল ইকোসিস্টেম সংযুক্ত আছে:",
                "১. **Workshop-Offline-Core** — এখনই কোনো বাড়তি সফটওয়্যার ছাড়াই Python দিয়ে সাইট সার্চ, কোড টেমপ্লেট ও ড্রাফট তৈরিতে সক্রিয়।",
                "২. **Ollama / llama.cpp / LM Studio** — আপনার Windows বা Linux মেশিনে `qwen2.5`, `llama3.2`, `deepseek-r1`, `gemma3`, `mistral`, `phi4`, `llava` ইত্যাদি চালালে স্টুডিও অটোমেটিক সেগুলোতে সুইচ করবে।",
                "৩. **GGUF ও HuggingFace Transformers** — `ws-content/ai-models/` ফোল্ডারে `.gguf` ফাইল রাখলে পুরোপুরি অফলাইনে ইন্টারনেট ছাড়াই চলবে।",
            ])
        else:
            lines.extend([
                "Workshop Offline AI Studio unifies every major open-source AI ecosystem:",
                "1. **Workshop-Offline-Core** — active right now with zero dependencies for local BM25 site RAG & code/content generation.",
                "2. **Ollama / llama.cpp / LM Studio** — run `qwen2.5`, `llama3.2`, `deepseek-r1`, `gemma3`, `mistral`, `phi4`, or `llava` locally and AI Studio auto-routes to them.",
                "3. **Local GGUF & Transformers** — place `.gguf` weights in `ws-content/ai-models/` for air-gapped offline execution.",
            ])
        return "\n".join(lines)

    if not lines:
        if bn:
            lines.append(
                f"আপনার অনুরোধ পাওয়া গেছে (`{prompt[:120]}`)। বর্তমানে **Workshop-Offline-Core** (পিওর পাইথন অফলাইন ইঞ্জিন) দিয়ে উত্তর দেওয়া হচ্ছে।"
            )
            lines.append(
                "পূর্ণাঙ্গ LLM চ্যাটের জন্য **Models** ট্যাব থেকে `qwen2.5:3b`, `llama3.2:3b` বা `deepseek-r1:1.5b` (Ollama / GGUF) চালু করলে স্বয়ংক্রিয়ভাবে ফুল নিউরাল মডেল ব্যবহৃত হবে। কোড বা পেজ জেনারেট করতে চাইলে 'HTML পেজ তৈরি করো' বা 'Python API কোড দাও' লিখে চেষ্টা করুন।"
            )
        else:
            lines.append(
                f"Processed offline via **Workshop-Offline-Core** (Pure Python). Prompt: `{prompt[:120]}`."
            )
            lines.append(
                "To unlock full generative LLM inference offline, start Ollama or load a `.gguf` model from the Models tab (`qwen2.5:3b`, `llama3.2:3b`, `deepseek-r1:1.5b`) and AI Studio will automatically switch to it."
            )
    else:
        if bn:
            lines.append("নোট: পূর্ণাঙ্গ নিউরাল LLM উত্তর পেতে আপনার লোকালে Ollama (`qwen2.5:3b` / `llama3.2:3b`) বা GGUF মডেল চালু করুন; এখনকার উত্তরটি লোকাল সাইট ডেটা থেকে অফলাইনে তৈরি হয়েছে।")
        else:
            lines.append("Note: Start local Ollama (`qwen2.5:3b` / `llama3.2:3b`) or a GGUF server for full generative synthesis on top of this local context.")
    return "\n".join(lines)


def _call_ollama(model: str, messages: list[dict[str, str]], cfg: dict[str, Any]) -> tuple[bool, str]:
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": float(cfg.get("temperature", 0.4)),
            "num_predict": int(cfg.get("max_tokens", 1024)),
        },
    }
    ok, _, data = _http_json(f"{cfg['ollama_url']}/api/chat", method="POST", payload=payload, timeout=90.0)
    if ok and isinstance(data, dict):
        msg = data.get("message")
        if isinstance(msg, dict) and msg.get("content"):
            return True, str(msg["content"])
        if data.get("response"):
            return True, str(data["response"])
    return False, str(data)


def _call_openai_local(model: str, messages: list[dict[str, str]], cfg: dict[str, Any]) -> tuple[bool, str]:
    base_oa = cfg["openai_local_url"].rstrip("/")
    chat_url = f"{base_oa}/chat/completions" if base_oa.endswith("/v1") else f"{base_oa}/v1/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": float(cfg.get("temperature", 0.4)),
        "max_tokens": int(cfg.get("max_tokens", 1024)),
        "stream": False,
    }
    ok, _, data = _http_json(chat_url, method="POST", payload=payload, timeout=90.0)
    if ok and isinstance(data, dict):
        choices = data.get("choices") or []
        if choices and isinstance(choices[0], dict):
            m = choices[0].get("message") or {}
            if m.get("content"):
                return True, str(m["content"])
    return False, str(data)


def _call_llama_cpp_python(model_id: str, messages: list[dict[str, str]], cfg: dict[str, Any]) -> tuple[bool, str]:
    fname = model_id[5:] if model_id.startswith("gguf:") else model_id
    if not GGUF_NAME_RE.fullmatch(fname):
        return False, "Invalid GGUF filename."
    base_dir = ai_models_dir()
    model_path = (base_dir / fname).resolve()
    if not str(model_path).startswith(str(base_dir) + os.sep) or not model_path.is_file():
        return False, "GGUF model file not found."
    try:
        from llama_cpp import Llama  # type: ignore
    except Exception:
        return False, "llama-cpp-python package is not installed."
    try:
        llm = Llama(model_path=str(model_path), n_ctx=2048, verbose=False)
        res = llm.create_chat_completion(
            messages=messages,
            temperature=float(cfg.get("temperature", 0.4)),
            max_tokens=int(cfg.get("max_tokens", 1024)),
        )
        txt = res["choices"][0]["message"]["content"]
        return True, str(txt)
    except Exception as exc:
        return False, str(exc)


def create_chat_session(title: str, model_id: str = "", backend: str = "auto", user_id: int = 0) -> int:
    _ensure_tables()
    cfg = get_ai_settings()
    m = model_id if MODEL_NAME_RE.fullmatch(model_id or "") else cfg["default_model"]
    b = backend if backend in ("auto", "ollama", "openai_local", "llama_cpp", "offline_core") else cfg["default_backend"]
    now = now_iso()
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.execute(
        f"INSERT INTO {p}ai_sessions (title, model_id, backend, user_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ((title or "New Offline Chat")[:100], m, b, int(user_id), now, now),
    )


def list_chat_sessions(limit: int = 20) -> list[dict[str, Any]]:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(
        f"SELECT * FROM {p}ai_sessions ORDER BY updated_at DESC, id DESC LIMIT ?",
        (max(1, min(50, int(limit))),),
    )


def get_session_messages(session_id: int) -> list[dict[str, Any]]:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(
        f"SELECT * FROM {p}ai_messages WHERE session_id = ? ORDER BY id ASC",
        (int(session_id),),
    )


def delete_chat_session(session_id: int) -> None:
    _ensure_tables()
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}ai_messages WHERE session_id = ?", (int(session_id),))
    wsdb.execute(f"DELETE FROM {p}ai_sessions WHERE id = ?", (int(session_id),))


def generate_offline_reply(
    prompt: str,
    model_id: str = "",
    backend: str = "auto",
    system_prompt: str = "",
    use_site_rag: bool = True,
    session_id: int = 0,
    user_id: int = 0,
) -> dict[str, Any]:
    _ensure_tables()
    clean_prompt = str(prompt or "").strip()
    if not clean_prompt:
        return {"ok": False, "error": "Prompt cannot be empty."}

    cfg = get_ai_settings()
    chosen_model = str(model_id or cfg["default_model"]).strip()
    if not MODEL_NAME_RE.fullmatch(chosen_model):
        chosen_model = "workshop-offline-core"
    chosen_backend = str(backend or cfg["default_backend"]).strip()
    if chosen_backend not in ("auto", "ollama", "openai_local", "llama_cpp", "offline_core"):
        chosen_backend = "auto"

    sys_msg = str(system_prompt or cfg["system_prompt"]).strip()
    context_hits = retrieve_site_context(clean_prompt, top_k=4) if use_site_rag else []

    if context_hits:
        ctx_block = "\n".join(f"[{h['source']}]\n{h['excerpt']}" for h in context_hits)
        sys_full = f"{sys_msg}\n\nLocal Workspace Context:\n{ctx_block}"
    else:
        sys_full = sys_msg

    history_rows = get_session_messages(session_id)[-8:] if session_id > 0 else []
    messages: list[dict[str, str]] = [{"role": "system", "content": sys_full}]
    for h in history_rows:
        if h.get("role") in ("user", "assistant"):
            messages.append({"role": str(h["role"]), "content": str(h["content"])})
    messages.append({"role": "user", "content": clean_prompt})

    t0 = time.monotonic()
    reply_text = ""
    backend_used = "offline_core"
    model_used = chosen_model

    if chosen_backend in ("auto", "llama_cpp") and chosen_model.startswith("gguf:"):
        ok_g, txt_g = _call_llama_cpp_python(chosen_model, messages, cfg)
        if ok_g:
            reply_text = txt_g
            backend_used = "llama_cpp"

    if not reply_text and chosen_backend in ("auto", "ollama") and chosen_model != "workshop-offline-core" and not chosen_model.startswith("gguf:"):
        ok_o, txt_o = _call_ollama(chosen_model, messages, cfg)
        if ok_o:
            reply_text = txt_o
            backend_used = "ollama"

    if not reply_text and chosen_backend in ("auto", "openai_local") and chosen_model != "workshop-offline-core" and not chosen_model.startswith("gguf:"):
        ok_l, txt_l = _call_openai_local(chosen_model, messages, cfg)
        if ok_l:
            reply_text = txt_l
            backend_used = "openai_local"

    if not reply_text:
        reply_text = _offline_core_reply(clean_prompt, context_hits, history_rows)
        backend_used = "offline_core"
        model_used = "workshop-offline-core"

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    tokens_est = max(1, len(reply_text.split()))

    if session_id <= 0:
        session_id = create_chat_session(clean_prompt[:55], model_used, backend_used, user_id=user_id)

    now = now_iso()
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(
        f"INSERT INTO {p}ai_messages (session_id, role, content, model_used, backend_used, tokens_est, created_at) VALUES (?, 'user', ?, ?, ?, ?, ?)",
        (session_id, clean_prompt, chosen_model, chosen_backend, max(1, len(clean_prompt.split())), now),
    )
    wsdb.execute(
        f"INSERT INTO {p}ai_messages (session_id, role, content, model_used, backend_used, tokens_est, created_at) VALUES (?, 'assistant', ?, ?, ?, ?, ?)",
        (session_id, reply_text, model_used, backend_used, tokens_est, now),
    )
    wsdb.execute(
        f"UPDATE {p}ai_sessions SET model_id = ?, backend = ?, updated_at = ? WHERE id = ?",
        (model_used, backend_used, now, session_id),
    )

    return {
        "ok": True,
        "session_id": session_id,
        "reply": reply_text,
        "model_used": model_used,
        "backend_used": backend_used,
        "tokens_est": tokens_est,
        "latency_ms": elapsed_ms,
        "context_sources": [h["source"] for h in context_hits],
    }


def save_ai_output_to_public_html(rel_path: str, content: str) -> tuple[bool, str]:
    clean = str(rel_path or "").strip().replace("\\", "/").lstrip("/")
    if not clean or ".." in clean.split("/") or any(ch in clean for ch in ("\x00", "\n", "\r")):
        return False, "Invalid relative file path."
    if clean.lower().endswith((".db", ".sqlite", ".sqlite3")):
        return False, "Cannot overwrite database files."
    base_dir = (ws_config.BASE_DIR / "public_html").resolve()
    target = (base_dir / clean).resolve()
    if not str(target).startswith(str(base_dir) + os.sep):
        return False, "Target file path must stay inside public_html/."
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(str(content or ""), encoding="utf-8")
    return True, f"Saved AI output directly to public_html/{clean}"


def save_ai_output_as_post_draft(title: str, content: str, user_id: int = 1) -> tuple[bool, str]:
    clean_title = str(title or "AI Studio Draft").strip()[:160] or "AI Studio Draft"
    clean_body = str(content or "").strip()
    if not clean_body:
        return False, "Generated content is empty."
    now = now_iso()
    p = ws_config.WS_TABLE_PREFIX
    new_id = wsdb.execute(
        f"""
        INSERT INTO {p}posts (
            post_author, post_date, post_date_gmt, post_content, post_title,
            post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type
        ) VALUES (?, ?, ?, ?, ?, '', 'draft', ?, ?, ?, 'post')
        """,
        (int(user_id or 1), now, now, clean_body, clean_title, slugify(clean_title), now, now),
    )
    return True, f"Saved AI draft post #{new_id} ('{clean_title}')."


def handle_ai_rest_api(
    method: str,
    path: str,
    query: dict[str, str],
    body_data: dict[str, Any] | None,
    current_user: dict[str, Any] | None,
    req_headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle `/ws-json/ai/v1/*` local offline AI REST requests."""
    from ws_compat.framework_bridge import verify_app_api_key
    from ws_includes.auth import authenticate_rest_header, current_user_can

    rest_user = current_user
    if not rest_user:
        api_auth = verify_app_api_key(req_headers)
        if api_auth:
            rest_user = api_auth["user"]
    if not rest_user and req_headers and req_headers.get("authorization"):
        rest_user = authenticate_rest_header(req_headers["authorization"])

    sub = path[len("/ws-json/ai/v1"):] if path.startswith("/ws-json/ai/v1") else (
        path[len("/wp-json/ai/v1"):] if path.startswith("/wp-json/ai/v1") else "/"
    )
    sub = sub.rstrip("/") or "/"

    if sub in ("/", "/status"):
        if not rest_user:
            return 401, {"ok": False, "error": "Authentication required."}
        engines = detect_ai_engines(probe_network=True)
        return 200, {
            "ok": True,
            "service": "Workshop Offline Open-Source AI Studio",
            "engines": engines,
            "settings": get_ai_settings(),
        }

    if sub == "/models" and method == "GET":
        if not rest_user:
            return 401, {"ok": False, "error": "Authentication required."}
        return 200, {"ok": True, "models": list_available_models(probe_network=True)}

    if sub == "/chat" and method == "POST":
        if not rest_user or not current_user_can(rest_user, "edit_posts"):
            return 401, {"ok": False, "error": "Authenticated session or API key required."}
        data = body_data or {}
        raw_sid = str(data.get("session_id", "0") or "0").strip()
        sid_val = int(raw_sid) if raw_sid.isdigit() else 0
        res = generate_offline_reply(
            prompt=str(data.get("prompt", "")),
            model_id=str(data.get("model", "")),
            backend=str(data.get("backend", "auto")),
            system_prompt=str(data.get("system_prompt", "")),
            use_site_rag=bool(data.get("use_site_rag", True)),
            session_id=sid_val,
            user_id=int(rest_user.get("ID", 0)),
        )
        return (200 if res.get("ok") else 400), res

    if sub == "/agent" and method == "POST":
        if not rest_user or not current_user_can(rest_user, "manage_options"):
            return 403, {"ok": False, "error": "Administrator privileges required for local workspace agent."}
        from ws_includes.ai_agent import run_agent_task
        data = body_data or {}
        raw_sid = str(data.get("session_id", "0") or "0").strip()
        res = run_agent_task(
            prompt=str(data.get("prompt", "")),
            project_scope=str(data.get("project_scope", "")),
            approval_mode=str(data.get("approval_mode", "ask")),
            model_id=str(data.get("model", "") or data.get("model_id", "")),
            backend=str(data.get("backend", "auto")),
            session_id=int(raw_sid) if raw_sid.isdigit() else 0,
            user_id=int(rest_user.get("ID", 0)),
        )
        return (200 if res.get("ok") else 400), res

    if sub == "/agent/start" and method == "POST":
        if not rest_user or not current_user_can(rest_user, "manage_options"):
            return 403, {"ok": False, "error": "Administrator privileges required for local workspace agent."}
        from ws_includes.ai_agent import start_agent_task
        data = body_data or {}
        raw_sid = str(data.get("session_id", "0") or "0").strip()
        res = start_agent_task(
            prompt=str(data.get("prompt", "")),
            project_scope=str(data.get("project_scope", "")),
            approval_mode=str(data.get("approval_mode", "ask")),
            model_id=str(data.get("model", "") or data.get("model_id", "")),
            backend=str(data.get("backend", "auto")),
            session_id=int(raw_sid) if raw_sid.isdigit() else 0,
            user_id=int(rest_user.get("ID", 0)),
        )
        return (200 if res.get("ok") else 400), res

    if sub == "/agent/status" and method == "GET":
        if not rest_user or not current_user_can(rest_user, "manage_options"):
            return 403, {"ok": False, "error": "Administrator privileges required."}
        from ws_includes.ai_agent import get_agent_run, get_session_runs
        raw_rid = str(query.get("run_id", "0") or "0").strip()
        if not raw_rid.isdigit() or int(raw_rid) <= 0:
            return 400, {"ok": False, "error": "Valid run_id required."}
        run_obj = get_agent_run(int(raw_rid))
        if not run_obj:
            return 404, {"ok": False, "error": "Run not found."}
        uid = int(rest_user.get("ID", 0))
        if int(run_obj.get("user_id") or 0) not in (0, uid):
            return 403, {"ok": False, "error": "Access denied for this agent run."}
        sess_id = int(run_obj.get("session_id") or run_obj["id"])
        return 200, {
            "ok": True,
            "run": run_obj,
            "session_runs": get_session_runs(sess_id),
        }

    if sub == "/agent/cancel" and method == "POST":
        if not rest_user or not current_user_can(rest_user, "manage_options"):
            return 403, {"ok": False, "error": "Administrator privileges required."}
        from ws_includes.ai_agent import cancel_agent_run, get_agent_run
        data = body_data or {}
        raw_rid = str(data.get("run_id", "0") or "0").strip()
        if not raw_rid.isdigit() or int(raw_rid) <= 0:
            return 400, {"ok": False, "error": "Valid run_id required."}
        run_obj = get_agent_run(int(raw_rid))
        if not run_obj:
            return 404, {"ok": False, "error": "Run not found."}
        uid = int(rest_user.get("ID", 0))
        if int(run_obj.get("user_id") or 0) not in (0, uid):
            return 403, {"ok": False, "error": "Access denied."}
        ok_c, msg_c = cancel_agent_run(int(raw_rid))
        return (200 if ok_c else 400), {"ok": ok_c, "message": msg_c}

    if sub == "/agent/approve" and method == "POST":
        if not rest_user or not current_user_can(rest_user, "manage_options"):
            return 403, {"ok": False, "error": "Administrator privileges required."}
        from ws_includes.ai_agent import approve_agent_run
        data = body_data or {}
        raw_rid = str(data.get("run_id", "0") or "0").strip()
        if not raw_rid.isdigit():
            return 400, {"ok": False, "error": "Valid run_id required."}
        ok_a, msg_a = approve_agent_run(int(raw_rid))
        return (200 if ok_a else 400), {"ok": ok_a, "message": msg_a}

    if sub == "/files" and method == "GET":
        if not rest_user or not current_user_can(rest_user, "manage_options"):
            return 403, {"ok": False, "error": "Administrator privileges required."}
        from ws_includes.ai_agent import list_workspace_files
        ok_f, fl, err_f = list_workspace_files(str(query.get("dir", "")), max_items=150)
        return (200 if ok_f else 400), {"ok": ok_f, "files": fl, "error": err_f}

    if sub == "/diagnostics" and method == "GET":
        if not rest_user or not current_user_can(rest_user, "manage_options"):
            return 403, {"ok": False, "error": "Administrator privileges required."}
        from ws_includes.ai_agent import run_workspace_diagnostics
        return 200, run_workspace_diagnostics(str(query.get("scope", "")))

    return 404, {"ok": False, "error": f"Unknown AI Studio endpoint: {path}"}
