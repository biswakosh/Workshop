"""Project-local REA CLI bridge for scoped reverse engineering tasks."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

BKCODE_DIR = Path(__file__).resolve().parents[1]
REA_PACKAGE_DIR = BKCODE_DIR / "rea" / "node_modules" / "rea-agents"
REA_ENTRY = REA_PACKAGE_DIR / "scripts" / "rea.mjs"
REA_PROFILE_DIR = BKCODE_DIR / ".state" / "rea" / "profile"


def node_binary() -> str:
    for candidate in (
        BKCODE_DIR / ".tools" / "node" / "node.exe",
        BKCODE_DIR / ".tools" / "node" / "bin" / "node.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    for candidate in (BKCODE_DIR / ".tools" / "node").glob("**/node.exe"):
        if candidate.is_file():
            return str(candidate)
    return shutil.which("node") or shutil.which("node.exe") or ""


def rea_status() -> dict[str, Any]:
    node = node_binary()
    return {
        "available": bool(node and REA_ENTRY.is_file()),
        "node": node,
        "entry": str(REA_ENTRY),
        "version": "7.0.0" if REA_ENTRY.is_file() else "",
    }


def analyze_local_target(
    workspace_root: str | Path,
    target: str,
    kind: str = "application",
    timeout_seconds: int = 600,
) -> tuple[bool, dict[str, Any]]:
    """Analyze an in-workspace JS/Electron application or static artifact.

    REA output is saved under BK Code/.state and a bounded summary is returned
    to the model, avoiding loading large application graphs into chat context.
    """
    root = Path(workspace_root).resolve()
    raw = str(target or "").strip().replace("\\", "/")
    if not raw or raw.startswith("/") or (len(raw) > 1 and raw[1] == ":") or ".." in raw.split("/"):
        return False, {"error": "Use a non-empty relative target path inside the active workspace."}
    if any(ch in raw for ch in ("\x00", "\r", "\n")):
        return False, {"error": "Target path contains invalid characters."}
    target_path = (root / raw).resolve()
    try:
        target_path.relative_to(root)
    except ValueError:
        return False, {"error": "REA targets must remain inside the active Workshop workspace."}
    if not target_path.exists() or not (target_path.is_file() or target_path.is_dir()):
        return False, {"error": f"Target does not exist or is not a regular file/directory: {raw}"}

    node = node_binary()
    if not node or not REA_ENTRY.is_file():
        return False, {
            "error": "REA is not installed. Install the pinned rea-agents package and Node.js runtime under BK Code.",
            "rea": rea_status(),
        }
    analysis_kind = str(kind or "application").strip().lower()
    if analysis_kind not in ("application", "artifact"):
        return False, {"error": "Analysis kind must be 'application' (JS/Electron app) or 'artifact' (binary/package)."}
    if analysis_kind == "application" and not (target_path.is_dir() or target_path.suffix.lower() == ".asar"):
        return False, {"error": "Application analysis requires an extracted JavaScript/Electron app directory or an .asar file."}
    if analysis_kind == "artifact" and not target_path.is_file():
        return False, {"error": "Artifact analysis requires a single file."}

    REA_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    (REA_PROFILE_DIR / ".cache" / "rea" / "evidence").mkdir(parents=True, exist_ok=True)
    command = "analyze-javascript-application" if analysis_kind == "application" else "inspect-artifact"
    args = [node, str(REA_ENTRY), command, str(target_path), "--json"]
    env = os.environ.copy()
    env["USERPROFILE"] = str(REA_PROFILE_DIR)
    env["HOME"] = str(REA_PROFILE_DIR)
    env["LOCALAPPDATA"] = str(REA_PROFILE_DIR / "localappdata")
    env["REA_CLI_RETAINED_EVIDENCE_BYTES"] = str(200 * 1024 * 1024)
    evidence_path = REA_PROFILE_DIR / ".cache" / "rea" / "evidence"
    try:
        result = subprocess.run(
            args,
            cwd=str(BKCODE_DIR),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(30, min(int(timeout_seconds), 1800)),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, {"error": f"REA exceeded the {timeout_seconds}-second analysis limit; partial Evidence may be retained at {evidence_path}."}
    except OSError as exc:
        return False, {"error": f"Could not start REA: {exc}"}

    output = result.stdout.strip()
    if result.returncode != 0:
        stderr_lines = [line for line in result.stderr.splitlines() if '"rea_progress"' not in line]
        failure_detail = "\n".join(stderr_lines).strip() or result.stderr.strip()
        if not failure_detail:
            try:
                error_obj = json.loads(output)
                failure_detail = json.dumps({
                    key: error_obj[key]
                    for key in ("error", "message", "code", "reason", "diagnostics", "ok", "status")
                    if key in error_obj
                }, ensure_ascii=False)
            except (ValueError, TypeError):
                failure_detail = output[-12000:]
        return False, {
            "error": f"REA {command} failed with exit code {result.returncode}.",
            "detail": failure_detail[-12000:],
            "evidence_directory": str(REA_PROFILE_DIR / ".cache" / "rea" / "evidence"),
        }
    try:
        report = json.loads(output) if output else {}
    except ValueError:
        report = {"summary_text": output[-20000:]}
    if not isinstance(report, dict):
        report = {"result": report}
    report["evidence_directory"] = str(REA_PROFILE_DIR / ".cache" / "rea" / "evidence")
    report["target"] = raw
    report["analysis_kind"] = analysis_kind
    if result.stderr.strip():
        report["diagnostics"] = result.stderr.strip()[-4000:]
    return True, report
