"""OpenHands SDK 1.66.0 + LiteLLM worker executed inside `BK Code/.venv` Python 3.12."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

os.environ.setdefault("OPENHANDS_SUPPRESS_BANNER", "1")
os.environ.setdefault("LITELLM_LOG", "ERROR")


def run_worker(payload: dict[str, Any]) -> dict[str, Any]:
    model = str(payload.get("model") or "").strip()
    api_key = str(payload.get("api_key") or "").strip()
    base_url = str(payload.get("base_url") or "").strip()
    messages = payload.get("messages") or []
    tools = payload.get("tools") or []
    temperature = max(0.0, min(1.5, float(payload.get("temperature", 0.2))))
    max_tokens = max(64, min(16384, int(payload.get("max_tokens", 2048))))
    use_openhands = bool(payload.get("use_openhands", True)) and not tools

    if not model:
        return {"ok": False, "error": "Missing model identifier."}

    if use_openhands:
        try:
            from openhands.sdk import Agent, Conversation, LLM
            from openhands.sdk.event import MessageEvent
            from openhands.sdk.llm import content_to_str

            bk_dir = Path(__file__).resolve().parents[1]
            state_dir = bk_dir / ".state" / "openhands"
            ws_dir = bk_dir / "workspaces" / "openhands-llm"
            state_dir.mkdir(parents=True, exist_ok=True)
            ws_dir.mkdir(parents=True, exist_ok=True)

            system_prompt = str(messages[0].get("content", "")) if messages else "You are BK Code."
            history = messages[1:][-18:] if len(messages) > 1 else []
            transcript = "\n\n".join(
                f"<{str(item.get('role', 'user')).upper()}>\n{str(item.get('content', ''))[:14000]}"
                for item in history
            )
            emitted: list[str] = []

            def on_event(event: Any) -> None:
                if not isinstance(event, MessageEvent):
                    return
                src = getattr(event.source, "value", str(event.source)).lower()
                if src == "agent":
                    text = "\n".join(content_to_str(event.llm_message.content)).strip()
                    if text:
                        emitted.append(text)

            llm_kwargs: dict[str, Any] = {
                "model": model,
                "api_key": api_key or "ollama",
                "temperature": temperature,
                "max_output_tokens": max_tokens,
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
            conv = Conversation(
                agent=agent,
                workspace=ws_dir,
                persistence_dir=state_dir / "conversations",
                callbacks=[on_event],
                max_iteration_per_run=1,
                stuck_detection=False,
                delete_on_close=True,
                tags={"project": "workshop-bkcode", "runtime": "openhands-worker"},
            )
            try:
                conv.send_message(transcript, sender="user")
                conv.run()
            finally:
                conv.close()

            if emitted:
                return {"ok": True, "text": emitted[-1], "tool_calls": [], "route": "openhands"}
        except Exception as exc:
            # Fall through to LiteLLM native tool-calling completion
            oh_err = f"{type(exc).__name__}: {exc}"
        else:
            oh_err = "OpenHands emitted no assistant message."
    else:
        oh_err = ""

    # Native LiteLLM completion with function-calling tool support
    try:
        import litellm

        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "timeout": 180,
        }
        if api_key:
            kwargs["api_key"] = api_key
        if base_url:
            kwargs["api_base"] = base_url
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        resp = litellm.completion(**kwargs)
        msg = resp.choices[0].message
        content = str(getattr(msg, "content", "") or "")
        raw_tc = getattr(msg, "tool_calls", None) or []
        parsed_tc: list[dict[str, Any]] = []
        for tc in raw_tc:
            fn = getattr(tc, "function", None)
            if not fn:
                continue
            name = str(getattr(fn, "name", "") or "")
            args_raw = getattr(fn, "arguments", "{}") or "{}"
            try:
                args = json.loads(args_raw) if isinstance(args_raw, str) else dict(args_raw)
            except Exception:
                try:
                    import json_repair
                    args = json_repair.loads(args_raw)
                except Exception:
                    args = {}
            if isinstance(args, dict):
                call_obj = {"tool": name}
                call_obj.update(args)
                parsed_tc.append(call_obj)
        return {
            "ok": True,
            "text": content,
            "tool_calls": parsed_tc,
            "route": "openhands+litellm",
        }
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        if oh_err:
            err_msg = f"{oh_err} | LiteLLM: {err_msg}"
        return {"ok": False, "error": err_msg}


if __name__ == "__main__":
    try:
        raw_in = sys.stdin.read()
        data = json.loads(raw_in or "{}")
        result = run_worker(data)
    except Exception as top_exc:
        result = {"ok": False, "error": f"Worker fatal error: {top_exc}"}
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    sys.stdout.flush()
