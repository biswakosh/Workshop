"""Provider-neutral cloud model catalog helpers for BK Code."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

BKCODE_DIR = Path(__file__).resolve().parents[1]
STATE_DIR = BKCODE_DIR / ".state"
CATALOG_CACHE = STATE_DIR / "cloud-model-catalog.json"
CATALOG_TTL = 900

PROVIDERS: list[dict[str, str]] = [
    {"id": "openrouter", "name": "OpenRouter", "model_prefix": "openrouter/", "api_key_env": "OPENROUTER_API_KEY", "catalog": "https://openrouter.ai/api/v1/models", "base_url": "https://openrouter.ai/api/v1"},
    {"id": "huggingface", "name": "Hugging Face Inference Providers", "model_prefix": "huggingface/", "api_key_env": "HF_TOKEN", "catalog": "https://router.huggingface.co/v1/models", "base_url": "https://router.huggingface.co/v1"},
    {"id": "together_ai", "name": "Together AI", "model_prefix": "together_ai/", "api_key_env": "TOGETHERAI_API_KEY", "catalog": "https://api.together.xyz/v1/models", "base_url": "https://api.together.xyz/v1"},
    {"id": "fireworks_ai", "name": "Fireworks AI", "model_prefix": "fireworks_ai/", "api_key_env": "FIREWORKS_API_KEY", "catalog": "https://api.fireworks.ai/inference/v1/models", "base_url": "https://api.fireworks.ai/inference/v1"},
    {"id": "deepinfra", "name": "DeepInfra", "model_prefix": "deepinfra/", "api_key_env": "DEEPINFRA_API_KEY", "catalog": "https://api.deepinfra.com/v1/openai/models", "base_url": "https://api.deepinfra.com/v1/openai"},
    {"id": "groq", "name": "Groq", "model_prefix": "groq/", "api_key_env": "GROQ_API_KEY", "catalog": "https://api.groq.com/openai/v1/models", "base_url": "https://api.groq.com/openai/v1"},
    {"id": "qwencloud", "name": "Qwen Cloud / DashScope", "model_prefix": "qwencloud/", "api_key_env": "DASHSCOPE_API_KEY", "catalog": "", "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"},
    {"id": "openai_compatible", "name": "Custom OpenAI-Compatible API", "model_prefix": "openai/", "api_key_env": "BKCODE_CUSTOM_API_KEY", "catalog": "", "base_url": ""},
]


def _read_cache() -> list[dict[str, Any]] | None:
    try:
        obj = json.loads(CATALOG_CACHE.read_text(encoding="utf-8"))
        if time.time() - float(obj.get("fetched_at", 0)) < CATALOG_TTL:
            return obj.get("models", [])
    except (OSError, ValueError, TypeError):
        return None
    return None


def _write_cache(models: list[dict[str, Any]]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    temp = CATALOG_CACHE.with_suffix(".tmp")
    temp.write_text(json.dumps({"fetched_at": time.time(), "models": models}, ensure_ascii=False), encoding="utf-8")
    temp.replace(CATALOG_CACHE)


def _fetch_models(url: str, api_key: str = "") -> list[dict[str, Any]]:
    headers = {"Accept": "application/json", "User-Agent": "BKCode-Model-Catalog/1.0"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
    except (OSError, ValueError, urllib.error.URLError, urllib.error.HTTPError):
        return []
    rows = payload.get("data", payload.get("models", [])) if isinstance(payload, dict) else []
    result: list[dict[str, Any]] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        mid = str(row.get("id") or row.get("name") or "").strip()
        if not mid:
            continue
        hf_id = row.get("hugging_face_id") or row.get("hf_model_id") or ""
        result.append({
            "id": mid,
            "name": str(row.get("name") or mid),
            "provider": str(row.get("owned_by") or row.get("provider") or "OpenRouter"),
            "open_weight_hint": bool(hf_id),
            "upstream_model": str(hf_id),
            "context_length": row.get("context_length") or row.get("max_input_tokens"),
            "pricing": row.get("pricing") or {},
            "supported_parameters": row.get("supported_parameters") or [],
            "license": str(row.get("license") or "Check model card/upstream license"),
        })
    return result


def cloud_catalog(force_refresh: bool = False) -> list[dict[str, Any]]:
    """Aggregate configured hosted catalogs. Metadata never guarantees an OSS license."""
    if not force_refresh:
        cached = _read_cache()
        if cached is not None:
            return cached
    models: list[dict[str, Any]] = []
    for provider in PROVIDERS:
        url = provider["catalog"]
        if not url or (provider["id"] != "openrouter" and not os.environ.get(provider["api_key_env"])):
            continue
        for item in _fetch_models(url, os.environ.get(provider["api_key_env"], "")):
            item["provider_id"] = provider["id"]
            item["provider_name"] = provider["name"]
            models.append(item)
    if models:
        _write_cache(models)
    return models


def openrouter_catalog(api_key: str = "", force_refresh: bool = False) -> list[dict[str, Any]]:
    """Backward-compatible alias for the aggregated catalog."""
    return cloud_catalog(force_refresh=force_refresh)


def provider_key_status() -> list[dict[str, str | bool]]:
    return [{
        "id": p["id"], "name": p["name"], "model_prefix": p["model_prefix"],
        "api_key_env": p["api_key_env"], "configured": bool(os.environ.get(p["api_key_env"])),
    } for p in PROVIDERS]
def provider_completion(provider_id: str, model_id: str, messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 2048) -> tuple[bool, str, str]:
    """Call a configured OpenAI-compatible provider without persisting credentials."""
    provider = next((p for p in PROVIDERS if p["id"] == provider_id), None)
    if not provider:
        return False, "", f"Unknown cloud provider: {provider_id}."
    api_key = os.environ.get(provider["api_key_env"], "").strip()
    if not api_key:
        return False, "", f"Set {provider['api_key_env']} in the Workshop server environment to use {provider['name']}."
    base_url = provider["base_url"] or os.environ.get("BKCODE_CUSTOM_API_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        return False, "", "Set BKCODE_CUSTOM_API_BASE_URL for the custom OpenAI-compatible provider."
    model = str(model_id or "").strip()
    if not model or len(model) > 200 or any(ch.isspace() for ch in model):
        return False, "", "Invalid OpenRouter model ID."
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": max(0.0, min(1.5, float(temperature))),
        "max_tokens": max(64, min(32768, int(max_tokens))),
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        base_url + "/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            **({"HTTP-Referer": "http://127.0.0.1:3000", "X-Title": "Workshop BK Code"} if provider_id == "openrouter" else {}),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            obj = json.loads(response.read().decode("utf-8", errors="replace"))
        text = str(obj["choices"][0]["message"].get("content") or "")
        if not text:
            return False, "", "The selected cloud model returned an empty response."
        return True, text, ""
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:700]
        return False, "", f"{provider['name']} returned HTTP {exc.code}: {detail}"
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        return False, "", f"{provider['name']} request failed: {exc}"


def openrouter_completion(model_id: str, messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 2048) -> tuple[bool, str, str]:
    return provider_completion("openrouter", model_id, messages, temperature, max_tokens)
