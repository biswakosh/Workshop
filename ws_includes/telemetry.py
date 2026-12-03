"""
Workshop Community Metrics & Opt-in Telemetry (`ws_includes/telemetry.py`).

Provides transparent, privacy-respecting tools for tracking open-source project adoption:
1. Public GitHub Repository Metrics (Stars, Forks, and Release Asset Download Counts)
2. Transparent Opt-In Community Telemetry (disabled by default, strict user consent,
   with visible payload preview and zero personal data / credentials).
"""

from __future__ import annotations

import json
import platform
import time
import urllib.error
import urllib.request
import uuid
from typing import Any
from urllib.parse import urlparse

import ws_config
from ws_includes.db import get_option, update_option
from ws_includes.update import (
    _github_get_json,
    get_current_core_version,
    normalize_github_repo,
)


def get_instance_id() -> str:
    """Return a persistent anonymous UUID for this Workshop CMS installation."""
    raw = str(get_option("ws_instance_id", "") or "").strip()
    if not raw:
        raw = str(uuid.uuid4())
        update_option("ws_instance_id", raw)
    return raw


def get_telemetry_settings() -> dict[str, Any]:
    raw = get_option("ws_telemetry_settings", {})
    if not isinstance(raw, dict):
        raw = {}
    return {
        "enabled": bool(raw.get("enabled", False)),  # Strict opt-in (disabled by default)
        "endpoint_url": str(raw.get("endpoint_url", "")).strip(),
        "last_ping_at": int(raw.get("last_ping_at", 0) or 0),
        "last_ping_status": str(raw.get("last_ping_status", "Never sent")),
        "instance_id": get_instance_id(),
    }


def save_telemetry_settings(enabled: bool, endpoint_url: str) -> tuple[bool, str, dict[str, Any]]:
    clean_url = str(endpoint_url or "").strip()
    if clean_url:
        parsed = urlparse(clean_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False, "Invalid telemetry endpoint URL. Provide a valid HTTP/HTTPS URL or leave blank.", get_telemetry_settings()

    cfg = get_telemetry_settings()
    cfg["enabled"] = bool(enabled)
    cfg["endpoint_url"] = clean_url
    update_option("ws_telemetry_settings", cfg)
    return True, "Telemetry settings saved successfully.", cfg


def get_telemetry_payload() -> dict[str, Any]:
    """Return the transparent, anonymous payload sent if telemetry is opted into."""
    return {
        "instance_id": get_instance_id(),
        "workshop_version": get_current_core_version(),
        "python_version": platform.python_version(),
        "os_platform": platform.system(),
        "db_engine": str(ws_config.WS_DB_ENGINE or "sqlite"),
        "timestamp": int(time.time()),
    }


def send_telemetry_ping(force: bool = False) -> tuple[bool, str]:
    """Send an anonymous telemetry heartbeat ping if explicitly enabled by admin."""
    cfg = get_telemetry_settings()
    if not cfg["enabled"] and not force:
        return False, "Community telemetry is currently disabled."
    if not cfg["endpoint_url"]:
        return False, "No telemetry endpoint URL configured."

    payload = get_telemetry_payload()
    data_bytes = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        cfg["endpoint_url"],
        data=data_bytes,
        headers={
            "Content-Type": "application/json",
            "User-Agent": f"Workshop-CMS-Telemetry/{payload['workshop_version']}",
        },
        method="POST",
    )
    now_ts = int(time.time())
    now_str = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(now_ts))
    try:
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            status_code = int(resp.status)
            cfg["last_ping_at"] = now_ts
            cfg["last_ping_status"] = f"HTTP {status_code} ({now_str})"
            update_option("ws_telemetry_settings", cfg)
            return True, f"Telemetry ping sent successfully (HTTP {status_code})."
    except urllib.error.HTTPError as exc:
        cfg["last_ping_at"] = now_ts
        cfg["last_ping_status"] = f"Failed HTTP {exc.code} ({now_str})"
        update_option("ws_telemetry_settings", cfg)
        return False, f"Telemetry endpoint returned HTTP {exc.code}."
    except Exception as exc:
        cfg["last_ping_at"] = now_ts
        cfg["last_ping_status"] = f"Error: {exc} ({now_str})"
        update_option("ws_telemetry_settings", cfg)
        return False, f"Failed to reach telemetry endpoint: {exc}"


def fetch_github_adoption_metrics(repo: str) -> dict[str, Any]:
    """Fetch public stars, forks, and total release download numbers from GitHub API."""
    norm = normalize_github_repo(repo)
    metrics: dict[str, Any] = {
        "repo": norm,
        "stars": 0,
        "forks": 0,
        "subscribers": 0,
        "open_issues": 0,
        "total_release_downloads": 0,
        "releases_count": 0,
        "checked_at": int(time.time()),
        "error": "",
    }

    # 1. Repo overview
    code_r, repo_data, err_r = _github_get_json(f"https://api.github.com/repos/{norm}")
    if code_r == 200 and isinstance(repo_data, dict):
        metrics["stars"] = int(repo_data.get("stargazers_count", 0) or 0)
        metrics["forks"] = int(repo_data.get("forks_count", 0) or 0)
        metrics["subscribers"] = int(repo_data.get("subscribers_count", 0) or 0)
        metrics["open_issues"] = int(repo_data.get("open_issues_count", 0) or 0)
    elif err_r:
        metrics["error"] = err_r

    # 2. Release download counts
    code_rel, rel_list, _ = _github_get_json(f"https://api.github.com/repos/{norm}/releases?per_page=10")
    if code_rel == 200 and isinstance(rel_list, list):
        metrics["releases_count"] = len(rel_list)
        total_downloads = 0
        for rel in rel_list:
            if isinstance(rel, dict):
                for asset in rel.get("assets", []):
                    if isinstance(asset, dict):
                        total_downloads += int(asset.get("download_count", 0) or 0)
        metrics["total_release_downloads"] = total_downloads

    return metrics
