"""
Workshop Automatic & Package Updater (`ws_admin/includes/class_ws_automatic_updater.py`).

Downloads official GitHub Release zipballs (strictly validated HTTPS hosts)
or admin-uploaded release `.zip` packages, verifies archive safety against ZipSlip,
creates a backup under `ws-content/upgrade/`, applies core file updates while
preserving user configuration, databases, media, plugins, themes, and `public_html`,
and runs schema synchronization (`init_schema()`).
"""

from __future__ import annotations

import shutil
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import ws_config
from ws_includes.db import get_option, init_schema, update_option
from ws_includes.update import get_current_core_version, ws_version_check

MODULE_VERSION = ws_config.WS_VERSION

ALLOWED_GITHUB_HOSTS = {
    "api.github.com",
    "github.com",
    "codeload.github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
}

# Never overwrite user configuration, databases, uploads, or hosted public_html projects
PROTECTED_TOP_ENTRIES = {
    "ws_config.py",
    "ws-content",
    "public_html",
    ".env",
    ".env.local",
    ".git",
    "node_modules",
    "__pycache__",
}


class _SafeGitHubRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlparse(str(newurl))
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or host not in ALLOWED_GITHUB_HOSTS:
            raise urllib.error.HTTPError(
                newurl,
                403,
                f"Blocked redirect to untrusted host '{host}'",
                headers,
                fp,
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _is_within_dir(target: Path, parent: Path) -> bool:
    try:
        target.resolve().relative_to(parent.resolve())
        return True
    except Exception:
        return False


def _download_github_zip(url: str, max_bytes: int = 128 * 1024 * 1024) -> tuple[bool, bytes, str]:
    parsed = urlparse(str(url or "").strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in ALLOWED_GITHUB_HOSTS:
        return False, b"", f"Blocked untrusted download host '{host}'. Only official GitHub HTTPS URLs are permitted."

    opener = urllib.request.build_opener(_SafeGitHubRedirectHandler())
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json, application/zip, application/octet-stream",
            "User-Agent": f"Workshop-CMS-Updater/{get_current_core_version()}",
        },
        method="GET",
    )
    try:
        with opener.open(req, timeout=30) as resp:
            chunks: list[bytes] = []
            total = 0
            while True:
                buf = resp.read(65536)
                if not buf:
                    break
                total += len(buf)
                if total > max_bytes:
                    return False, b"", "Downloaded archive exceeds 128 MB safety limit."
                chunks.append(buf)
            return True, b"".join(chunks), ""
    except Exception as exc:
        return False, b"", f"Failed to download update package: {exc}"


def _record_update_history(entry: dict[str, Any]) -> None:
    history = get_option("ws_update_history", [])
    if not isinstance(history, list):
        history = []
    history.insert(0, entry)
    update_option("ws_update_history", history[:25])


def get_update_history() -> list[dict[str, Any]]:
    raw = get_option("ws_update_history", [])
    return raw if isinstance(raw, list) else []


def apply_update_zip_bytes(
    zip_bytes: bytes,
    target_version: str = "",
    source_label: str = "GitHub Release",
) -> tuple[bool, str, dict[str, Any]]:
    """Safely extract and install an update ZIP package into BASE_DIR."""
    if not zip_bytes:
        return False, "Empty update archive received.", {}

    base_dir = ws_config.BASE_DIR.resolve()
    upgrade_root = (ws_config.WS_CONTENT_DIR / "upgrade").resolve()
    upgrade_root.mkdir(parents=True, exist_ok=True)

    ts = time.strftime("%Y%m%d-%H%M%S")
    backup_dir = upgrade_root / f"backup-{ts}"

    with tempfile.TemporaryDirectory(prefix="ws_upd_") as tmp_str:
        tmp_dir = Path(tmp_str).resolve()
        zip_path = tmp_dir / "package.zip"
        stage_dir = tmp_dir / "extracted"
        stage_dir.mkdir(parents=True, exist_ok=True)
        zip_path.write_bytes(zip_bytes)

        try:
            total_uncompressed = 0
            max_uncompressed = 256 * 1024 * 1024
            with zipfile.ZipFile(zip_path, "r") as zf:
                for info in zf.infolist():
                    if info.filename.startswith("__MACOSX") or info.is_dir():
                        continue
                    unix_mode = (info.external_attr >> 16) & 0o170000
                    if unix_mode == 0o120000:
                        continue
                    rel_member = info.filename.replace("\\", "/").lstrip("/")
                    if not rel_member or ".." in Path(rel_member).parts or "\x00" in rel_member:
                        continue
                    total_uncompressed += int(info.file_size or 0)
                    if total_uncompressed > max_uncompressed:
                        return False, "Update package exceeds 256 MB uncompressed safety limit.", {}
                    dest = (stage_dir / rel_member).resolve()
                    if not _is_within_dir(dest, stage_dir):
                        continue
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src, open(dest, "wb") as out:
                        shutil.copyfileobj(src, out)
        except zipfile.BadZipFile:
            return False, "Invalid ZIP archive format.", {}
        except Exception as exc:
            return False, f"Failed to unpack update archive: {exc}", {}

        # Unwrap GitHub's single top-level directory (`owner-repo-sha/`)
        children = [p for p in stage_dir.iterdir()]
        payload_root = stage_dir
        if len(children) == 1 and children[0].is_dir():
            payload_root = children[0]

        files_to_copy = [p for p in payload_root.rglob("*") if p.is_file()]
        if not files_to_copy:
            return False, "Update archive contains no installable files.", {}

        # Basic sanity check: ensure package looks like Workshop CMS (not arbitrary unrelated archive)
        expected_markers = any(
            (payload_root / marker).exists()
            for marker in ("manage.py", "workshop", "ws_admin", "ws_includes")
        )
        if not expected_markers:
            return False, "Archive rejected: missing Workshop CMS core directories (`manage.py`, `workshop/`, `ws_admin/`, or `ws_includes/`).", {}

        applied_count = 0
        backed_up_count = 0
        skipped_count = 0
        backup_dir.mkdir(parents=True, exist_ok=True)

        for src_file in files_to_copy:
            rel_path = src_file.relative_to(payload_root)
            top_part = rel_path.parts[0] if rel_path.parts else ""
            if not top_part or top_part in PROTECTED_TOP_ENTRIES or "__pycache__" in rel_path.parts:
                skipped_count += 1
                continue

            dest_file = (base_dir / rel_path).resolve()
            if not _is_within_dir(dest_file, base_dir):
                skipped_count += 1
                continue

            if dest_file.is_file():
                b_dest = backup_dir / rel_path
                b_dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest_file, b_dest)
                backed_up_count += 1

            dest_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dest_file)
            applied_count += 1

        # Re-run schema sync cleanly after updating files
        try:
            init_schema()
        except Exception:
            pass

        prev_ver = get_current_core_version()
        final_ver = target_version.strip().lstrip("vV") if target_version else prev_ver
        if target_version:
            update_option("ws_installed_core_version", final_ver)

        summary = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
            "from_version": prev_ver,
            "to_version": final_ver,
            "source": source_label,
            "applied_files": applied_count,
            "backed_up_files": backed_up_count,
            "skipped_protected": skipped_count,
            "backup_dir": str(backup_dir.relative_to(base_dir)),
        }
        _record_update_history(summary)
        ws_version_check(force=True)
        return (
            True,
            f"Successfully installed update ({applied_count} core file(s) updated, {backed_up_count} backed up to '{summary['backup_dir']}').",
            summary,
        )


def apply_github_update(zipball_url: str, target_version: str = "", repo: str = "") -> tuple[bool, str, dict[str, Any]]:
    ok, data, err = _download_github_zip(zipball_url)
    if not ok:
        return False, err, {}
    label = f"GitHub ({repo})" if repo else "GitHub Release"
    return apply_update_zip_bytes(data, target_version=target_version, source_label=label)
