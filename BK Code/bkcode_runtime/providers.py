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
    {"id": "anthropic", "name": "Anthropic Claude", "model_prefix": "anthropic/", "api_key_env": "ANTHROPIC_API_KEY", "catalog": "", "base_url": "https://api.anthropic.com/v1"},
    {"id": "openai_official", "name": "OpenAI (ChatGPT API)", "model_prefix": "openai_api/", "api_key_env": "OPENAI_API_KEY", "catalog": "", "base_url": "https://api.openai.com/v1"},
    {"id": "gemini", "name": "Google Gemini (OpenAI API)", "model_prefix": "gemini/", "api_key_env": "GEMINI_API_KEY", "catalog": "", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"},
    {"id": "deepseek", "name": "DeepSeek API", "model_prefix": "deepseek/", "api_key_env": "DEEPSEEK_API_KEY", "catalog": "", "base_url": "https://api.deepseek.com/v1"},
    {"id": "groq", "name": "Groq", "model_prefix": "groq/", "api_key_env": "GROQ_API_KEY", "catalog": "https://api.groq.com/openai/v1/models", "base_url": "https://api.groq.com/openai/v1"},
    {"id": "huggingface", "name": "Hugging Face Inference Providers", "model_prefix": "huggingface/", "api_key_env": "HF_TOKEN", "catalog": "https://router.huggingface.co/v1/models", "base_url": "https://router.huggingface.co/v1"},
    {"id": "together_ai", "name": "Together AI", "model_prefix": "together_ai/", "api_key_env": "TOGETHERAI_API_KEY", "catalog": "https://api.together.xyz/v1/models", "base_url": "https://api.together.xyz/v1"},
    {"id": "fireworks_ai", "name": "Fireworks AI", "model_prefix": "fireworks_ai/", "api_key_env": "FIREWORKS_API_KEY", "catalog": "https://api.fireworks.ai/inference/v1/models", "base_url": "https://api.fireworks.ai/inference/v1"},
    {"id": "deepinfra", "name": "DeepInfra", "model_prefix": "deepinfra/", "api_key_env": "DEEPINFRA_API_KEY", "catalog": "https://api.deepinfra.com/v1/openai/models", "base_url": "https://api.deepinfra.com/v1/openai"},
    {"id": "qwencloud", "name": "Qwen Cloud / DashScope", "model_prefix": "qwencloud/", "api_key_env": "DASHSCOPE_API_KEY", "catalog": "", "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"},
    {"id": "openai_compatible", "name": "Custom OpenAI-Compatible API", "model_prefix": "openai/", "api_key_env": "BKCODE_CUSTOM_API_KEY", "catalog": "", "base_url": ""},
]


def first_configured_provider() -> tuple[str, str] | None:
    """Return (provider_id, default_model_slug) for the first provider with an env API key."""
    preferred_models = {
        "anthropic": "claude-sonnet-4-20250514",
        "openai_official": "gpt-4o",
        "gemini": "gemini-2.5-flash",
        "openrouter": "qwen/qwen3-coder:free",
        "deepseek": "deepseek-chat",
        "groq": "llama-3.3-70b-versatile",
        "together_ai": "Qwen/Qwen2.5-Coder-32B-Instruct",
        "fireworks_ai": "accounts/fireworks/models/qwen2p5-coder-32b-instruct",
        "deepinfra": "Qwen/Qwen2.5-Coder-32B-Instruct",
        "huggingface": "Qwen/Qwen2.5-Coder-32B-Instruct",
        "qwencloud": "qwen-coder-plus",
    }
    for p in PROVIDERS:
        if os.environ.get(p["api_key_env"], "").strip():
            pid = p["id"]
            if pid == "openai_compatible" and not os.environ.get("BKCODE_CUSTOM_API_BASE_URL", "").strip():
                continue
            slug = preferred_models.get(pid) or os.environ.get("BKCODE_CUSTOM_MODEL", "gpt-4o-mini")
            return pid, slug
    return None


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


def _anthropic_completion(
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
    tools: list[dict[str, Any]] | None = None,
) -> tuple[bool, str, list[dict[str, Any]], str]:
    system_parts = [str(m.get("content", "")) for m in messages if m.get("role") == "system"]
    chat_msgs = [
        {"role": "assistant" if m.get("role") == "assistant" else "user", "content": str(m.get("content", ""))}
        for m in messages
        if m.get("role") != "system"
    ]
    body_obj: dict[str, Any] = {
        "model": model,
        "max_tokens": max(256, min(16384, int(max_tokens))),
        "temperature": max(0.0, min(1.0, float(temperature))),
        "messages": chat_msgs or [{"role": "user", "content": "Hello"}],
    }
    if system_parts:
        body_obj["system"] = "\n\n".join(system_parts)
    if tools:
        anth_tools = []
        for t in tools:
            fn = t.get("function") or {}
            if fn.get("name"):
                anth_tools.append({
                    "name": fn["name"],
                    "description": fn.get("description", ""),
                    "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
                })
        if anth_tools:
            body_obj["tools"] = anth_tools

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body_obj).encode("utf-8"),
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            obj = json.loads(response.read().decode("utf-8", errors="replace"))
        texts: list[str] = []
        parsed_tools: list[dict[str, Any]] = []
        for blk in obj.get("content", []):
            if not isinstance(blk, dict):
                continue
            if blk.get("type") == "text":
                texts.append(str(blk.get("text") or ""))
            elif blk.get("type") == "tool_use":
                inp = blk.get("input") or {}
                if isinstance(inp, dict):
                    tc = {"tool": str(blk.get("name") or "")}
                    tc.update(inp)
                    parsed_tools.append(tc)
        joined = "\n".join(texts).strip()
        if not joined and not parsed_tools:
            return False, "", [], "Anthropic returned an empty response."
        return True, joined, parsed_tools, ""
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:700]
        return False, "", [], f"Anthropic returned HTTP {exc.code}: {detail}"
    except Exception as exc:
        return False, "", [], f"Anthropic request failed: {exc}"


def provider_completion_with_tools(
    provider_id: str,
    model_id: str,
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 2048,
    tools: list[dict[str, Any]] | None = None,
) -> tuple[bool, str, list[dict[str, Any]], str]:
    """Call a configured provider with optional native function/tool calling."""
    provider = next((p for p in PROVIDERS if p["id"] == provider_id), None)
    if not provider:
        return False, "", [], f"Unknown cloud provider: {provider_id}."
    api_key = os.environ.get(provider["api_key_env"], "").strip()
    if not api_key:
        return False, "", [], f"Set {provider['api_key_env']} in the Workshop server environment to use {provider['name']}."
    model = str(model_id or "").strip()
    if not model or len(model) > 200 or any(ch.isspace() for ch in model):
        return False, "", [], "Invalid cloud model ID."

    if provider_id == "anthropic":
        return _anthropic_completion(api_key, model, messages, temperature, max_tokens, tools=tools)

    base_url = provider["base_url"] or os.environ.get("BKCODE_CUSTOM_API_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        return False, "", [], "Set BKCODE_CUSTOM_API_BASE_URL for the custom OpenAI-compatible provider."

    body_dict: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": max(0.0, min(1.5, float(temperature))),
        "max_tokens": max(64, min(32768, int(max_tokens))),
        "stream": False,
    }
    if tools:
        body_dict["tools"] = tools
        body_dict["tool_choice"] = "auto"

    payload = json.dumps(body_dict).encode("utf-8")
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
        msg = obj["choices"][0]["message"]
        text = str(msg.get("content") or "")
        parsed_tools: list[dict[str, Any]] = []
        for tc in msg.get("tool_calls") or []:
            if not isinstance(tc, dict):
                continue
            fn = tc.get("function") or {}
            name = str(fn.get("name") or "")
            raw_args = fn.get("arguments") or "{}"
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except Exception:
                args = {}
            if name and isinstance(args, dict):
                call = {"tool": name}
                call.update(args)
                parsed_tools.append(call)
        if not text and not parsed_tools:
            return False, "", [], "The selected cloud model returned an empty response."
        return True, text, parsed_tools, ""
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:700]
        return False, "", [], f"{provider['name']} returned HTTP {exc.code}: {detail}"
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        return False, "", [], f"{provider['name']} request failed: {exc}"


def provider_completion(provider_id: str, model_id: str, messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 2048) -> tuple[bool, str, str]:
    """Call a configured OpenAI/Anthropic-compatible provider without persisting credentials."""
    ok, text, _, err = provider_completion_with_tools(provider_id, model_id, messages, temperature, max_tokens, tools=None)
    return ok, text, err


def openrouter_completion(model_id: str, messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 2048) -> tuple[bool, str, str]:
    return provider_completion("openrouter", model_id, messages, temperature, max_tokens)
