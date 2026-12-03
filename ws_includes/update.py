"""
Workshop Core, Plugin, and Theme Update Checks (`ws_includes/update.py`).
Python equivalent of `wp-includes/update.php`.

Performs transparent, read-only public HTTPS requests to the configured
GitHub Releases/Tags API (default: `biswakosh/Workshop`) without sending
any user emails, domains, IPs, or identifying site telemetry.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from typing import Any

import ws_config
from ws_includes.db import get_option, update_option
from ws_includes.version import ws_version

DEFAULT_GITHUB_REPO = "biswakosh/Workshop"
CACHE_TTL_SECONDS = 6 * 3600
_BG_CHECK_LOCK = threading.Lock()
_BG_CHECK_RUNNING = False


def normalize_github_repo(repo: str) -> str:
    """Validate and normalize an `owner/repo` slug strictly (preventing SSRF)."""
    raw = str(repo or "").strip()
    if raw.startswith(("https://github.com/", "http://github.com/")):
        raw = raw.split("github.com/", 1)[1]
    raw = raw.strip("/ ").removesuffix(".git")
    if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", raw):
        return raw
    return DEFAULT_GITHUB_REPO


def parse_semver(ver_str: str) -> tuple[int, ...]:
    """Convert a version tag like `v1.2.3-beta` into comparable integer parts."""
    cleaned = str(ver_str or "").strip().lstrip("vV")
    nums = re.findall(r"\d+", cleaned)
    if not nums:
        return (0, 0, 0)
    parts = [int(n) for n in nums[:4]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def get_current_core_version() -> str:
    """Return active Workshop version (preferring newly applied core update if higher)."""
    installed = str(get_option("ws_installed_core_version", "") or "").strip()
    base = str(getattr(ws_config, "WS_VERSION", ws_version) or ws_version).strip()
    if installed and parse_semver(installed) > parse_semver(base):
        return installed
    return base


def get_update_settings() -> dict[str, Any]:
    raw = get_option("ws_update_settings", {})
    if not isinstance(raw, dict):
        raw = {}
    repo = normalize_github_repo(str(raw.get("github_repo", DEFAULT_GITHUB_REPO)))
    channel = str(raw.get("channel", "stable")).strip().lower()
    if channel not in ("stable", "prerelease"):
        channel = "stable"
    return {
        "github_repo": repo,
        "auto_check": bool(raw.get("auto_check", True)),
        "channel": channel,
    }


def save_update_settings(github_repo: str, auto_check: bool, channel: str = "stable") -> tuple[bool, str, dict[str, Any]]:
    raw = str(github_repo or "").strip()
    if raw.startswith(("https://github.com/", "http://github.com/")):
        raw = raw.split("github.com/", 1)[1]
    raw = raw.strip("/ ").removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", raw):
        return False, "Invalid GitHub repository format. Use owner/repository (for example: biswakosh/Workshop).", get_update_settings()
    clean_channel = "prerelease" if str(channel).strip().lower() == "prerelease" else "stable"
    cfg = {
        "github_repo": raw,
        "auto_check": bool(auto_check),
        "channel": clean_channel,
    }
    update_option("ws_update_settings", cfg)
    return True, f"Updated GitHub release source to '{raw}'.", cfg


def _github_get_json(url: str, timeout: float = 8.0) -> tuple[int, Any, str]:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"Workshop-CMS-Updater/{get_current_core_version()}",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), json.loads(raw), ""
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        return int(exc.code), None, err_body or str(exc)
    except Exception as exc:
        return 0, None, str(exc)


def fetch_github_latest_release(repo: str, channel: str = "stable") -> dict[str, Any]:
    """Query public GitHub Releases (or fallback to Tags) without sending user/site PII."""
    norm_repo = normalize_github_repo(repo)
    current_ver = get_current_core_version()
    now_ts = int(time.time())
    checked_iso = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(now_ts))

    base_info: dict[str, Any] = {
        "repo": norm_repo,
        "version": current_ver,
        "current_version": current_ver,
        "latest_version": current_ver,
        "has_update": False,
        "status": "latest",
        "release_name": "",
        "release_notes": "",
        "published_at": "",
        "html_url": f"https://github.com/{norm_repo}/releases",
        "zipball_url": "",
        "checked_at": now_ts,
        "checked_label": checked_iso,
        "source": "github_releases",
        "error": "",
    }

    release_data: dict[str, Any] | None = None
    if channel == "prerelease":
        code, items, err = _github_get_json(f"https://api.github.com/repos/{norm_repo}/releases?per_page=5")
        if code == 200 and isinstance(items, list) and items:
            release_data = items[0]
    else:
        code, obj, err = _github_get_json(f"https://api.github.com/repos/{norm_repo}/releases/latest")
        if code == 200 and isinstance(obj, dict):
            release_data = obj
        elif code == 404:
            # Try listing releases (in case only pre-release exists) or tags
            code2, items2, _ = _github_get_json(f"https://api.github.com/repos/{norm_repo}/releases?per_page=3")
            if code2 == 200 and isinstance(items2, list) and items2:
                release_data = items2[0]
            else:
                code_t, tags, err_t = _github_get_json(f"https://api.github.com/repos/{norm_repo}/tags?per_page=5")
                if code_t == 200 and isinstance(tags, list) and tags:
                    top_tag = tags[0]
                    tag_name = str(top_tag.get("name", "")).strip()
                    remote_ver = tag_name.lstrip("vV") or current_ver
                    has_upd = parse_semver(remote_ver) > parse_semver(current_ver)
                    base_info.update({
                        "latest_version": remote_ver,
                        "has_update": has_upd,
                        "status": "update_available" if has_upd else "latest",
                        "release_name": f"Tag {tag_name}",
                        "release_notes": "Detected via GitHub Repository Tags.",
                        "html_url": f"https://github.com/{norm_repo}/releases/tag/{tag_name}",
                        "zipball_url": str(top_tag.get("zipball_url", "")),
                        "source": "github_tags",
                    })
                    return base_info
                if code_t == 200 and isinstance(tags, list) and not tags:
                    base_info["release_notes"] = "No published GitHub releases or version tags found yet."
                    base_info["status"] = "latest"
                    return base_info
                base_info["error"] = f"GitHub API ({code_t or code}): {err_t or err}"
                base_info["status"] = "error"
                return base_info
        else:
            base_info["error"] = f"GitHub API ({code}): {err}"
            base_info["status"] = "error"
            return base_info

    if isinstance(release_data, dict):
        tag_name = str(release_data.get("tag_name") or "").strip()
        remote_ver = tag_name.lstrip("vV") or current_ver
        has_upd = parse_semver(remote_ver) > parse_semver(current_ver)
        zip_url = str(release_data.get("zipball_url") or "")
        for asset in release_data.get("assets") or []:
            if isinstance(asset, dict):
                aname = str(asset.get("name") or "").lower()
                if aname.endswith(".zip") and asset.get("browser_download_url"):
                    zip_url = str(asset["browser_download_url"])
                    break
        base_info.update({
            "latest_version": remote_ver,
            "has_update": has_upd,
            "status": "update_available" if has_upd else "latest",
            "release_name": str(release_data.get("name") or tag_name or remote_ver),
            "release_notes": str(release_data.get("body") or "").strip(),
            "published_at": str(release_data.get("published_at") or "").strip(),
            "html_url": str(release_data.get("html_url") or base_info["html_url"]),
            "zipball_url": zip_url,
            "source": "github_releases",
        })
    return base_info


def ws_version_check(force: bool = False) -> dict[str, Any]:
    """Check GitHub for new Workshop CMS releases (with 6-hour transient cache)."""
    settings = get_update_settings()
    cached = get_option("_site_transient_update_core", {})
    now_ts = int(time.time())
    if (
        not force
        and isinstance(cached, dict)
        and cached.get("repo") == settings["github_repo"]
        and (now_ts - int(cached.get("checked_at") or 0)) < CACHE_TTL_SECONDS
    ):
        cur = get_current_core_version()
        cached_copy = dict(cached)
        cached_copy["current_version"] = cur
        latest = str(cached_copy.get("latest_version") or cur)
        cached_copy["has_update"] = parse_semver(latest) > parse_semver(cur)
        cached_copy["status"] = "update_available" if cached_copy["has_update"] else cached_copy.get("status", "latest")
        return cached_copy

    info = fetch_github_latest_release(settings["github_repo"], channel=settings["channel"])
    update_option("_site_transient_update_core", info)
    return info


def get_cached_update_status(trigger_background: bool = True) -> dict[str, Any]:
    """Return cached update state fast; optionally refresh stale cache in a daemon thread."""
    global _BG_CHECK_RUNNING
    settings = get_update_settings()
    cached = get_option("_site_transient_update_core", {})
    cur = get_current_core_version()
    now_ts = int(time.time())

    is_stale = (
        not isinstance(cached, dict)
        or cached.get("repo") != settings["github_repo"]
        or (now_ts - int(cached.get("checked_at") or 0)) >= CACHE_TTL_SECONDS
    )

    if is_stale and trigger_background and settings["auto_check"]:
        with _BG_CHECK_LOCK:
            if not _BG_CHECK_RUNNING:
                _BG_CHECK_RUNNING = True

                def _bg() -> None:
                    global _BG_CHECK_RUNNING
                    try:
                        ws_version_check(force=True)
                    except Exception:
                        pass
                    finally:
                        _BG_CHECK_RUNNING = False

                threading.Thread(target=_bg, daemon=True, name="ws-github-update-check").start()

    if not isinstance(cached, dict) or not cached:
        return {
            "repo": settings["github_repo"],
            "current_version": cur,
            "latest_version": cur,
            "has_update": False,
            "status": "unchecked",
            "checked_at": 0,
            "checked_label": "Not checked yet",
            "html_url": f"https://github.com/{settings['github_repo']}/releases",
            "zipball_url": "",
            "release_name": "",
            "release_notes": "",
            "published_at": "",
            "error": "",
        }

    latest = str(cached.get("latest_version") or cur)
    has_upd = parse_semver(latest) > parse_semver(cur)
    result = dict(cached)
    result["current_version"] = cur
    result["has_update"] = has_upd
    if has_upd:
        result["status"] = "update_available"
    return result


def ws_update_plugins() -> dict[str, Any]:
    return get_option("_site_transient_update_plugins", {"checked": {}, "response": {}})


def ws_update_themes() -> dict[str, Any]:
    return get_option("_site_transient_update_themes", {"checked": {}, "response": {}})


wp_version_check = ws_version_check
wp_update_plugins = ws_update_plugins
wp_update_themes = ws_update_themes
