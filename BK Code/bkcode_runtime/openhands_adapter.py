"""OpenHands SDK model adapter; Workshop retains its guarded workspace tools."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

BKCODE_DIR = Path(__file__).resolve().parents[1]
STATE_DIR = BKCODE_DIR / ".state" / "openhands"
WORKSPACE_DIR = BKCODE_DIR / "workspaces" / "openhands-llm"


def _provider_model(model_id: str, backend: str, cfg: dict[str, Any]) -> tuple[str, str, str]:
    """Return LiteLLM model, API key, and optional base URL for OpenHands."""
    prefix, slash, slug = str(model_id or "").partition("/")
    if slash and prefix in {"openrouter", "huggingface", "together_ai", "fireworks_ai", "deepinfra", "groq"}:
        env_by_provider = {
            "openrouter": "OPENROUTER_API_KEY",
            "huggingface": "HF_TOKEN",
            "together_ai": "TOGETHERAI_API_KEY",
            "fireworks_ai": "FIREWORKS_API_KEY",
            "deepinfra": "DEEPINFRA_API_KEY",
            "groq": "GROQ_API_KEY",
        }
        return f"{prefix}/{slug}", os.environ.get(env_by_provider[prefix], ""), ""
    if slash and prefix == "qwencloud":
        return f"openai/{slug}", os.environ.get("DASHSCOPE_API_KEY", ""), "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    if slash and prefix == "openai":
        base = os.environ.get("BKCODE_CUSTOM_API_BASE_URL", "").strip()
        return f"openai/{slug}", os.environ.get("BKCODE_CUSTOM_API_KEY", ""), base
    if backend in {"ollama", "auto"} and model_id not in ("", "workshop-offline-core") and not model_id.startswith("gguf:"):
        return f"ollama_chat/{model_id}", "ollama", str(cfg.get("ollama_url") or "http://127.0.0.1:11435")
    if backend == "openai_local":
        return f"openai/{model_id}", "local", str(cfg.get("openai_local_url") or "")
    return "", "", ""


def completion(model_id: str, backend: str, messages: list[dict[str, str]], cfg: dict[str, Any]) -> tuple[bool, str, str]:
    """Run one model turn through an OpenHands Agent with no direct OS tools.

    BK Code's own workspace tools receive the JSON reply and enforce the
    existing path checks, diff staging, backups, and user approval flow.
    """
    model, api_key, base_url = _provider_model(model_id, backend, cfg)
    if not model:
        return False, "", "This model route is not configured for the OpenHands adapter."
    if not api_key and not model.startswith("ollama_chat/"):
        return False, "", "The selected model provider has no API key configured in the Workshop server environment."

    try:
        from openhands.sdk import Agent, Conversation, LLM
        from openhands.sdk.event import MessageEvent
        from openhands.sdk.llm import content_to_str
    except Exception as exc:
        return False, "", f"OpenHands SDK is unavailable: {exc}"

    system_prompt = str(messages[0].get("content", "")) if messages else "You are BK Code."
    history = messages[1:] if len(messages) > 1 else []
    history = history[-18:]
    transcript = "\n\n".join(
        f"<{str(item.get('role', 'user')).upper()}>\n{str(item.get('content', ''))[:12000]}"
        for item in history
    )
    if not transcript:
        return False, "", "No user message was provided to OpenHands."

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    emitted: list[str] = []

    def on_event(event: Any) -> None:
        if not isinstance(event, MessageEvent):
            return
        source = getattr(event.source, "value", str(event.source)).lower()
        if source == "agent":
            text = "\n".join(content_to_str(event.llm_message.content)).strip()
            if text:
                emitted.append(text)

    try:
        llm_kwargs: dict[str, Any] = {
            "model": model,
            "api_key": api_key or "ollama",
            "temperature": max(0.0, min(1.5, float(cfg.get("temperature", 0.2)))),
            "max_output_tokens": max(64, min(8192, int(cfg.get("max_tokens", 2048)))),
            "num_retries": 0,
            "timeout": 180,
        }
        if base_url:
            if model.startswith("ollama_chat/"):
                llm_kwargs["ollama_base_url"] = base_url
            else:
                llm_kwargs["base_url"] = base_url
        llm = LLM(**llm_kwargs)
        agent = Agent(llm=llm, tools=[], include_default_tools=[], system_prompt=system_prompt)
        conversation = Conversation(
            agent=agent,
            workspace=WORKSPACE_DIR,
            persistence_dir=STATE_DIR / "conversations",
            callbacks=[on_event],
            max_iteration_per_run=1,
            stuck_detection=False,
            delete_on_close=True,
            tags={"project": "workshop-bkcode", "runtime": "openhands-model-adapter"},
        )
        try:
            conversation.send_message(transcript, sender="user")
            conversation.run()
        finally:
            conversation.close()
    except Exception as exc:
        return False, "", f"OpenHands model call failed: {type(exc).__name__}: {exc}"

    if emitted:
        return True, emitted[-1], "openhands"
    return False, "", "OpenHands returned no assistant text event."
