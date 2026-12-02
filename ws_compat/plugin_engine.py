"""
Workshop Plugin Engine (`ws_compat/plugin_engine.py`).
Supports both Native Python Workshop Plugins (`*.py`) and WordPress PHP Plugins (`*.php` + `.zip` upload).
"""

import importlib.util
import io
import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any

import ws_config
from ws_compat.php_bridge import inspect_and_bridge_php_plugin, parse_plugin_headers
from ws_includes.db import get_option, update_option
from ws_includes.hooks import do_action, registry


def _plugins_root() -> Path:
    ws_config.WS_PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
    return ws_config.WS_PLUGINS_DIR


def get_active_plugins() -> list[str]:
    val = get_option("active_plugins", [])
    if isinstance(val, str):
        try:
            val = json.loads(val)
        except Exception:
            val = []
    return list(val) if isinstance(val, list) else []


def discover_plugins() -> list[dict[str, Any]]:
    root = _plugins_root()
    active = set(get_active_plugins())
    plugins: list[dict[str, Any]] = []

    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if entry.name == "index.php" or entry.name.startswith("."):
            continue

        # Single-file Python plugin (*.py)
        if entry.is_file() and entry.suffix == ".py":
            meta = _read_python_plugin_meta(entry)
            plugins.append(
                {
                    "file": entry.name,
                    "name": meta.get("name", entry.stem.replace("-", " ").title()),
                    "version": meta.get("version", "1.0.0"),
                    "author": meta.get("author", "Workshop Community"),
                    "description": meta.get("description", "Native Python Workshop plugin."),
                    "runtime": "Python Native",
                    "active": entry.name in active,
                    "compat": {"actions": meta.get("actions", []), "shortcodes": meta.get("shortcodes", [])},
                }
            )
            continue

        # Single-file WordPress PHP plugin (*.php)
        if entry.is_file() and entry.suffix == ".php":
            info = inspect_and_bridge_php_plugin(entry, entry.name, activate_hooks=False)
            hdr = info["headers"]
            if hdr.get("name"):
                plugins.append(
                    {
                        "file": entry.name,
                        "name": hdr["name"],
                        "version": hdr.get("version", "1.0"),
                        "author": hdr.get("author", "Community"),
                        "description": hdr.get("description", ""),
                        "runtime": "WordPress PHP Bridge",
                        "active": entry.name in active,
                        "compat": info,
                    }
                )
            continue

        # Directory plugin (Python plugin.py or WordPress *.php)
        if entry.is_dir():
            py_main = entry / "plugin.py"
            if py_main.exists():
                rel = f"{entry.name}/plugin.py"
                meta = _read_python_plugin_meta(py_main)
                plugins.append(
                    {
                        "file": rel,
                        "name": meta.get("name", entry.name.replace("-", " ").title()),
                        "version": meta.get("version", "1.0.0"),
                        "author": meta.get("author", "Workshop Community"),
                        "description": meta.get("description", "Native Python Workshop plugin."),
                        "runtime": "Python Native",
                        "active": rel in active,
                        "compat": {"actions": meta.get("actions", []), "shortcodes": meta.get("shortcodes", [])},
                    }
                )
                continue

            # Look for main PHP plugin file with Plugin Name header
            for php_file in sorted(entry.glob("*.php")):
                info = inspect_and_bridge_php_plugin(php_file, f"{entry.name}/{php_file.name}", activate_hooks=False)
                hdr = info["headers"]
                if hdr.get("name"):
                    rel = f"{entry.name}/{php_file.name}"
                    plugins.append(
                        {
                            "file": rel,
                            "name": hdr["name"],
                            "version": hdr.get("version", "1.0"),
                            "author": hdr.get("author", "Community"),
                            "description": hdr.get("description", ""),
                            "runtime": "WordPress PHP Bridge",
                            "active": rel in active,
                            "compat": info,
                        }
                    )
                    break

    return plugins


def list_plugins() -> list[dict[str, Any]]:
    return discover_plugins()


def _read_python_plugin_meta(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="ignore")[:4096]
    meta: dict[str, Any] = {}
    m = re.search(r"PLUGIN_META\s*=\s*(\{.*?\})", text, re.DOTALL)
    if m:
        try:
            meta = eval(m.group(1), {"__builtins__": {}}, {})
        except Exception:
            meta = {}
    meta["actions"] = re.findall(r"add_action\s*\(\s*['\"]([^'\"]+)['\"]", text)
    meta["shortcodes"] = re.findall(r"add_shortcode\s*\(\s*['\"]([^'\"]+)['\"]", text)
    return meta


def load_active_plugins() -> None:
    """Reset hook registry and load all active Python & WordPress PHP plugins."""
    registry.reset()
    root = _plugins_root()
    for rel in get_active_plugins():
        plugin_path = root / rel
        if not plugin_path.exists():
            continue
        if plugin_path.suffix == ".py":
            try:
                spec = importlib.util.spec_from_file_location(f"ws_plugin_{plugin_path.stem}", plugin_path)
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    if hasattr(mod, "register"):
                        mod.register()
            except Exception as exc:
                print(f"[Workshop Plugin Error] {rel}: {exc}")
        elif plugin_path.suffix == ".php":
            inspect_and_bridge_php_plugin(plugin_path, rel, activate_hooks=True)

    do_action("init")
    do_action("admin_menu")


def toggle_plugin(plugin_file: str, activate: bool) -> None:
    active = get_active_plugins()
    if activate and plugin_file not in active:
        active.append(plugin_file)
    elif not activate and plugin_file in active:
        active.remove(plugin_file)
    update_option("active_plugins", active)
    load_active_plugins()


def install_plugin_zip(raw_bytes: bytes) -> tuple[bool, str]:
    """Extract and validate an uploaded WordPress PHP or Workshop Python plugin .zip package."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile:
        return False, "Invalid ZIP archive."

    names = [n for n in zf.namelist() if not n.startswith("__MACOSX")]
    if not names:
        return False, "ZIP archive is empty."

    has_code = any(n.endswith(".php") or n.endswith(".py") for n in names)
    if not has_code:
        return False, "No .php or .py plugin files found in archive."

    top_dirs = {n.split("/")[0] for n in names if "/" in n}
    root = _plugins_root()
    if len(top_dirs) == 1:
        slug = re.sub(r"[^a-zA-Z0-9_-]", "", next(iter(top_dirs)))
        dest = root / slug
        if dest.exists():
            shutil.rmtree(dest)
        prefix_target = root
    else:
        slug = f"uploaded-plugin-{len(list(root.iterdir())) + 1}"
        prefix_target = root / slug
        prefix_target.mkdir(parents=True, exist_ok=True)

    for info in zf.infolist():
        if info.filename.startswith("__MACOSX") or info.is_dir():
            continue
        rel = Path(info.filename)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        target = prefix_target / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(target, "wb") as out:
            shutil.copyfileobj(src, out)

    return True, f"Plugin '{slug}' installed successfully and ready to activate."


def delete_plugin(plugin_file: str) -> tuple[bool, str]:
    """Deactivate (if active) and permanently delete an installed plugin file or folder."""
    cleaned = str(plugin_file or "").strip().replace("\\", "/")
    if not cleaned or cleaned == "index.php" or cleaned.startswith("/") or ".." in Path(cleaned).parts:
        return False, "Invalid plugin identifier."

    root = _plugins_root().resolve()
    rel_path = Path(cleaned)

    # Determine whether plugin is a directory-based plugin or top-level single file
    if len(rel_path.parts) > 1:
        target = (root / rel_path.parts[0]).resolve()
        if target.parent != root or not target.is_dir():
            return False, f"Plugin folder '{rel_path.parts[0]}' not found."
        is_dir = True
    else:
        target = (root / cleaned).resolve()
        if target.parent != root or not target.exists():
            return False, f"Plugin '{cleaned}' not found."
        is_dir = target.is_dir()

    # Deactivate if currently active
    active = get_active_plugins()
    if cleaned in active:
        toggle_plugin(cleaned, False)

    if is_dir:
        shutil.rmtree(target)
    else:
        target.unlink()

    load_active_plugins()
    return True, f"Plugin '{cleaned}' deleted permanently."
