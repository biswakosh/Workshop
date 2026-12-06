"""
Workshop CMS Configuration (Python equivalent of wp-config.php).
Defines active database engine/credentials (loaded dynamically from `ws-content/db-config.json`),
table prefix, content paths, security keys, and defaults.
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
_VENDOR_DIR = BASE_DIR / "ws_vendor"
if _VENDOR_DIR.is_dir() and str(_VENDOR_DIR) not in sys.path:
    sys.path.insert(0, str(_VENDOR_DIR))

WS_VERSION = "1.0.0"
WS_COMPAT_WP_VERSION = "6.7"

# Security & Session Secret Key
WS_SECRET_KEY = os.environ.get(
    "WS_SECRET_KEY",
    "workshop-cms-dev-secret-key-2026-change-in-production",
)
WS_AUTH_COOKIE = "workshop_logged_in"

# Content, Theme, Plugin & App Runtime directories
WS_CONTENT_DIR = BASE_DIR / "ws-content"
WS_THEMES_DIR = WS_CONTENT_DIR / "themes"
WS_PLUGINS_DIR = WS_CONTENT_DIR / "plugins"
WS_UPLOADS_DIR = WS_CONTENT_DIR / "uploads"
WS_APPS_DIR = WS_CONTENT_DIR / "apps"
WS_DB_CONFIG_FILE = WS_CONTENT_DIR / "db-config.json"

# Default Site Settings
WS_DEFAULT_SITE_TITLE = "Workshop"
WS_DEFAULT_TAGLINE = "Crafted with Workshop CMS — Open Source in Python"
WS_DEFAULT_THEME = "workshop-studio"
WS_DEBUG = os.environ.get("WS_DEBUG", "false").lower() == "true"

# Active Database Settings (populated by reload_db_config)
WS_DB_ENGINE: str = "sqlite"
WS_DB_HOST: str = "127.0.0.1"
WS_DB_PORT: int = 0
WS_DB_NAME: str = "workshop"
WS_DB_USER: str = ""
WS_DB_PASSWORD: str = ""
WS_DB_SSL: bool = False
WS_DB_PATH: str = str(WS_CONTENT_DIR / "workshop.db")
WS_TABLE_PREFIX: str = "ws_"


def _sanitize_prefix(prefix: str) -> str:
    cleaned = (prefix or "ws_").strip()
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,19}", cleaned):
        return "ws_"
    return cleaned


def load_db_config() -> dict[str, Any]:
    """Load persisted DB config from `ws-content/db-config.json` with env fallback."""
    default_cfg: dict[str, Any] = {
        "engine": os.environ.get("WS_DB_ENGINE", "sqlite").lower().strip() or "sqlite",
        "host": os.environ.get("WS_DB_HOST", "127.0.0.1"),
        "port": int(os.environ.get("WS_DB_PORT", "0") or 0),
        "database": os.environ.get("WS_DB_NAME", "workshop"),
        "user": os.environ.get("WS_DB_USER", ""),
        "password": os.environ.get("WS_DB_PASSWORD", ""),
        "ssl": os.environ.get("WS_DB_SSL", "false").lower() == "true",
        "sqlite_path": os.environ.get("WS_DB_PATH", str(WS_CONTENT_DIR / "workshop.db")),
        "prefix": _sanitize_prefix(os.environ.get("WS_TABLE_PREFIX", "ws_")),
    }
    if WS_DB_CONFIG_FILE.is_file():
        try:
            raw = json.loads(WS_DB_CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k in ("engine", "host", "database", "user", "password", "sqlite_path"):
                    if k in raw and raw[k] is not None:
                        default_cfg[k] = str(raw[k])
                if "port" in raw and raw["port"] is not None:
                    try:
                        default_cfg["port"] = int(raw["port"])
                    except Exception:
                        pass
                if "ssl" in raw:
                    default_cfg["ssl"] = bool(raw["ssl"])
                if "prefix" in raw and raw["prefix"]:
                    default_cfg["prefix"] = _sanitize_prefix(str(raw["prefix"]))
        except Exception:
            pass
    default_cfg["engine"] = str(default_cfg.get("engine", "sqlite")).lower().strip() or "sqlite"
    if default_cfg["engine"] == "sqlite":
        sq_raw = str(default_cfg.get("sqlite_path", "")).strip()
        default_local_db = str(WS_CONTENT_DIR / "workshop.db")
        if not sq_raw:
            default_cfg["sqlite_path"] = default_local_db
        else:
            sq_path = Path(sq_raw)
            if os.name == "nt" and sq_raw.startswith("/app/"):
                # Container-style paths stored in db-config.json should resolve
                # to the matching drive-root path on Windows (for example,
                # /app/applet/... -> C:\app\applet\...).
                drive_root = Path(BASE_DIR.anchor)
                windows_path = drive_root.joinpath(*sq_raw.lstrip("/").split("/"))
                if windows_path.is_file():
                    sq_path = windows_path
                    default_cfg["sqlite_path"] = str(windows_path)
            if not sq_path.is_file() and sq_raw.startswith("/app/") and BASE_DIR != Path("/app/applet"):
                default_cfg["sqlite_path"] = default_local_db
    return default_cfg


def reload_db_config() -> dict[str, Any]:
    """Reload module-level WS_DB_* settings from disk."""
    global WS_DB_ENGINE, WS_DB_HOST, WS_DB_PORT, WS_DB_NAME
    global WS_DB_USER, WS_DB_PASSWORD, WS_DB_SSL, WS_DB_PATH, WS_TABLE_PREFIX
    cfg = load_db_config()
    WS_DB_ENGINE = cfg["engine"]
    WS_DB_HOST = cfg["host"]
    WS_DB_PORT = int(cfg["port"] or 0)
    WS_DB_NAME = cfg["database"]
    WS_DB_USER = cfg["user"]
    WS_DB_PASSWORD = cfg["password"]
    WS_DB_SSL = bool(cfg["ssl"])
    WS_DB_PATH = cfg["sqlite_path"]
    WS_TABLE_PREFIX = cfg["prefix"]
    return cfg


def save_db_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Persist multi-database config cleanly to `ws-content/db-config.json` and activate."""
    WS_CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    clean = {
        "engine": str(cfg.get("engine", "sqlite")).lower().strip() or "sqlite",
        "host": str(cfg.get("host", "127.0.0.1")).strip() or "127.0.0.1",
        "port": int(cfg.get("port") or 0),
        "database": str(cfg.get("database", "workshop")).strip() or "workshop",
        "user": str(cfg.get("user", "")).strip(),
        "password": str(cfg.get("password", "")),
        "ssl": bool(cfg.get("ssl", False)),
        "sqlite_path": str(cfg.get("sqlite_path", str(WS_CONTENT_DIR / "workshop.db"))).strip()
        or str(WS_CONTENT_DIR / "workshop.db"),
        "prefix": _sanitize_prefix(str(cfg.get("prefix", "ws_"))),
    }
    WS_DB_CONFIG_FILE.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    try:
        os.chmod(str(WS_DB_CONFIG_FILE), 0o600)
    except Exception:
        pass
    return reload_db_config()


def get_db_config(mask_password: bool = False) -> dict[str, Any]:
    """Return active database configuration dictionary."""
    cfg = {
        "engine": WS_DB_ENGINE,
        "host": WS_DB_HOST,
        "port": WS_DB_PORT,
        "database": WS_DB_NAME,
        "user": WS_DB_USER,
        "password": "••••••••" if (mask_password and WS_DB_PASSWORD) else ("" if mask_password else WS_DB_PASSWORD),
        "ssl": WS_DB_SSL,
        "sqlite_path": WS_DB_PATH,
        "prefix": WS_TABLE_PREFIX,
    }
    return cfg


reload_db_config()
