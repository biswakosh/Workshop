"""OpenHands SDK model & tool adapter bridging Workshop Python with `BK Code/.venv`."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

BKCODE_DIR = Path(__file__).resolve().parents[1]
STATE_DIR = BKCODE_DIR / ".state" / "openhands"
WORKSPACE_DIR = BKCODE_DIR / "workspaces" / "openhands-llm"
WORKER_SCRIPT = Path(__file__).resolve().with_name("openhands_worker.py")


def venv_python_path() -> Path | None:
    for cand in (
        BKCODE_DIR / ".venv" / "bin" / "python",
        BKCODE_DIR / ".venv" / "bin" / "python3",
        BKCODE_DIR / ".venv" / "Scripts" / "python.exe",
    ):
        if cand.is_file():
            return cand
    return None


def _provider_model(model_id: str, backend: str, cfg: dict[str, Any]) -> tuple[str, str, str]:
    """Return LiteLLM model, API key, and optional base URL for OpenHands."""
    prefix, slash, slug = str(model_id or "").partition("/")
    if slash and prefix in {"openrouter", "huggingface", "together_ai", "fireworks_ai", "deepinfra", "groq", "anthropic", "deepseek"}:
        env_by_provider = {
            "openrouter": "OPENROUTER_API_KEY",
            "huggingface": "HF_TOKEN",
            "together_ai": "TOGETHERAI_API_KEY",
            "fireworks_ai": "FIREWORKS_API_KEY",
            "deepinfra": "DEEPINFRA_API_KEY",
            "groq": "GROQ_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "deepseek": "DEEPSEEK_API_KEY",
        }
        return f"{prefix}/{slug}", os.environ.get(env_by_provider[prefix], ""), ""
    if slash and prefix == "openai_api":
        return f"openai/{slug}", os.environ.get("OPENAI_API_KEY", ""), ""
    if slash and prefix == "gemini":
        return f"gemini/{slug}", os.environ.get("GEMINI_API_KEY", ""), ""
    if slash and prefix == "qwencloud":
        return f"openai/{slug}", os.environ.get("DASHSCOPE_API_KEY", ""), "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    if slash and prefix == "openai":
        base = os.environ.get("BKCODE_CUSTOM_API_BASE_URL", "").strip()
        return f"openai/{slug}", os.environ.get("BKCODE_CUSTOM_API_KEY", ""), base
    if backend in {"ollama", "auto"} and model_id not in ("", "workshop-offline-core", "auto-hybrid") and not model_id.startswith("gguf:"):
        return f"ollama_chat/{model_id}", "ollama", str(cfg.get("ollama_url") or "http://127.0.0.1:11435")
    if backend == "openai_local":
        return f"openai/{model_id}", "local", str(cfg.get("openai_local_url") or "")
    return "", "", ""


def completion_with_tools(
    model_id: str,
    backend: str,
    messages: list[dict[str, str]],
    cfg: dict[str, Any],
    tools: list[dict[str, Any]] | None = None,
) -> tuple[bool, str, list[dict[str, Any]], str]:
    """Run one model turn through `BK Code/.venv` OpenHands SDK + LiteLLM with optional tools."""
    model, api_key, base_url = _provider_model(model_id, backend, cfg)
    if not model:
        return False, "", [], "This model route is not configured for OpenHands."
    if not api_key and not model.startswith("ollama_chat/") and backend != "openai_local":
        return False, "", [], "The selected model provider has no API key configured in the server environment."

    payload = {
        "model": model,
        "api_key": api_key,
        "base_url": base_url,
        "messages": messages,
        "tools": tools or [],
        "temperature": max(0.0, min(1.5, float(cfg.get("temperature", 0.2)))),
        "max_tokens": max(64, min(16384, int(cfg.get("max_tokens", 2048)))),
        "use_openhands": not bool(tools),
    }

    py_bin = venv_python_path()
    if py_bin is not None and WORKER_SCRIPT.is_file():
        env = os.environ.copy()
        env["OPENHANDS_SUPPRESS_BANNER"] = "1"
        env["LITELLM_LOG"] = "ERROR"
        try:
            proc = subprocess.run(
                [str(py_bin), str(WORKER_SCRIPT)],
                input=json.dumps(payload, ensure_ascii=False),
                cwd=str(BKCODE_DIR),
                env=env,
                capture_output=True,
                text=True,
                timeout=190,
                shell=False,
            )
            raw_out = (proc.stdout or "").strip()
            if raw_out:
                # Worker prints a single JSON line at stdout
                last_line = raw_out.splitlines()[-1]
                res = json.loads(last_line)
                if res.get("ok"):
                    return (
                        True,
                        str(res.get("text") or ""),
                        list(res.get("tool_calls") or []),
                        str(res.get("route") or "openhands"),
                    )
                return False, "", [], str(res.get("error") or "OpenHands worker failed.")
            return False, "", [], (proc.stderr or "OpenHands worker produced no output.").strip()[:400]
        except Exception as exc:
            return False, "", [], f"OpenHands worker invocation failed: {exc}"

    # Fallback: in-process if openhands.sdk is installed in current Python
    try:
        from bkcode_runtime.openhands_worker import run_worker

        res = run_worker(payload)
        if res.get("ok"):
            return True, str(res.get("text") or ""), list(res.get("tool_calls") or []), str(res.get("route") or "openhands")
        return False, "", [], str(res.get("error") or "OpenHands in-process failed.")
    except Exception as exc:
        return False, "", [], f"OpenHands SDK is unavailable: {exc}"


def completion(model_id: str, backend: str, messages: list[dict[str, str]], cfg: dict[str, Any]) -> tuple[bool, str, str]:
    ok, text, _, route_or_err = completion_with_tools(model_id, backend, messages, cfg, tools=None)
    return ok, text, route_or_err
