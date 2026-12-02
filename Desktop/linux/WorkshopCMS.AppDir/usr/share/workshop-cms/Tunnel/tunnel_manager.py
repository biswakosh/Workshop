#!/usr/bin/env python3
"""
Workshop CMS — Worldwide Publishing Tunnel Manager (`Tunnel/tunnel_manager.py`).

Exposes a locally running Workshop CMS + `public_html` server on your personal PC
and Wi-Fi network securely to the internet via encrypted tunnels (`cloudflared`,
`ngrok`, or `ssh_reverse`) without router port forwarding or a static public IP.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

TUNNEL_DIR = Path(__file__).resolve().parent
BIN_DIR = (TUNNEL_DIR / "bin").resolve()
LOG_DIR = (TUNNEL_DIR / "logs").resolve()
CONFIG_PATH = (TUNNEL_DIR / "tunnel_config.json").resolve()
STATE_PATH = (TUNNEL_DIR / "logs" / "tunnel_state.json").resolve()
ENV_PATH = (TUNNEL_DIR / ".env").resolve()

ALLOWED_PROVIDERS = ("cloudflare", "ngrok", "ssh_reverse")
DOMAIN_RE = re.compile(r"^(?:[a-zA-Z0-9-]{1,63}\.)+[a-zA-Z]{2,24}$")
PUBLIC_URL_RE = re.compile(r"https://[a-zA-Z0-9.-]+\.(?:trycloudflare\.com|ngrok-free\.app|ngrok\.io|lhr\.life)")

CLOUDFLARED_RELEASE_URLS = {
    ("Linux", "x86_64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
    ("Linux", "aarch64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64",
    ("Darwin", "arm64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-arm64.tgz",
    ("Darwin", "x86_64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-amd64.tgz",
    ("Windows", "AMD64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe",
}


def _ensure_dirs() -> None:
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def _is_within(path: Path, base: Path) -> bool:
    try:
        pr = path.resolve()
        br = base.resolve()
        return pr == br or str(pr).startswith(str(br) + os.sep)
    except Exception:
        return False


def _load_local_env() -> dict[str, str]:
    env = dict(os.environ)
    if ENV_PATH.is_file() and _is_within(ENV_PATH, TUNNEL_DIR):
        for line in ENV_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            val = v.strip().strip('"').strip("'")
            if key and key not in env:
                env[key] = val
    return env


def load_config() -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "app_name": "Workshop CMS Worldwide Tunnel",
        "local_host": "127.0.0.1",
        "local_port": 3000,
        "provider": "cloudflare",
        "mode": "quick",
        "public_domain": "",
        "auto_restart": True,
        "restart_delay_seconds": 5,
        "https_only": True,
    }
    if CONFIG_PATH.is_file():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                defaults.update(raw)
        except Exception:
            pass
    return defaults


def validate_port(port: int) -> int:
    if not (1024 <= int(port) <= 65535):
        raise ValueError(f"Port must be between 1024 and 65535 (got {port}).")
    return int(port)


def find_tunnel_binary(provider: str) -> str | None:
    if provider == "cloudflare":
        names = ["cloudflared.exe", "cloudflared"] if platform.system() == "Windows" else ["cloudflared"]
    elif provider == "ngrok":
        names = ["ngrok.exe", "ngrok"] if platform.system() == "Windows" else ["ngrok"]
    elif provider == "ssh_reverse":
        names = ["ssh.exe", "ssh"] if platform.system() == "Windows" else ["ssh"]
    else:
        return None

    for name in names:
        local_bin = (BIN_DIR / name).resolve()
        if _is_within(local_bin, BIN_DIR) and local_bin.is_file():
            return str(local_bin)
        found = shutil.which(name)
        if found:
            return found
    return None


def install_cloudflared() -> Path:
    _ensure_dirs()
    sys_name = platform.system()
    arch = platform.machine()
    if arch in ("x86_64", "amd64", "AMD64"):
        arch_key = "AMD64" if sys_name == "Windows" else "x86_64"
    elif arch in ("arm64", "aarch64"):
        arch_key = "arm64" if sys_name == "Darwin" else "aarch64"
    else:
        arch_key = arch

    url = CLOUDFLARED_RELEASE_URLS.get((sys_name, arch_key))
    if not url:
        raise RuntimeError(f"Unsupported OS/architecture for auto-download: {sys_name}/{arch}")

    if sys_name == "Windows":
        dest = BIN_DIR / "cloudflared.exe"
        urllib.request.urlretrieve(url, str(dest))
    elif url.endswith(".tgz"):
        import tarfile
        tgz_path = BIN_DIR / "cloudflared.tgz"
        urllib.request.urlretrieve(url, str(tgz_path))
        with tarfile.open(tgz_path, "r:gz") as tf:
            for m in tf.getmembers():
                if m.name.endswith("cloudflared") and m.isfile():
                    data = tf.extractfile(m)
                    if data:
                        dest = BIN_DIR / "cloudflared"
                        dest.write_bytes(data.read())
                        os.chmod(dest, 0o755)
        tgz_path.unlink(missing_ok=True)
        dest = BIN_DIR / "cloudflared"
    else:
        dest = BIN_DIR / "cloudflared"
        urllib.request.urlretrieve(url, str(dest))
        os.chmod(dest, 0o755)

    return dest


def build_command(
    provider: str,
    mode: str,
    local_host: str,
    local_port: int,
    env: dict[str, str],
) -> tuple[list[str], dict[str, str]]:
    if provider not in ALLOWED_PROVIDERS:
        raise ValueError(f"Provider must be one of {ALLOWED_PROVIDERS}.")
    port = validate_port(local_port)
    host = "127.0.0.1" if local_host in ("127.0.0.1", "localhost", "0.0.0.0") else "127.0.0.1"
    binary = find_tunnel_binary(provider)
    if not binary:
        raise FileNotFoundError(
            f"'{provider}' binary not found. Install it or run with --install-cloudflared."
        )

    proc_env = dict(env)
    if provider == "cloudflare":
        if mode == "named":
            token = proc_env.get("CLOUDFLARE_TUNNEL_TOKEN", "").strip()
            if token:
                return [binary, "tunnel", "--no-autoupdate", "run", "--token", token], proc_env
            cfg_yml = TUNNEL_DIR / "cloudflared-config.yml"
            if cfg_yml.is_file():
                return [binary, "tunnel", "--no-autoupdate", "--config", str(cfg_yml), "run"], proc_env
            raise RuntimeError("Set CLOUDFLARE_TUNNEL_TOKEN in Tunnel/.env or environment for named mode.")
        return [binary, "tunnel", "--no-autoupdate", "--url", f"http://{host}:{port}"], proc_env

    if provider == "ngrok":
        return [binary, "http", f"{host}:{port}", "--log=stdout"], proc_env

    ssh_target = proc_env.get("WORKSHOP_SSH_TARGET", "nokey@localhost.run").strip()
    if not re.fullmatch(r"[a-zA-Z0-9._-]+@[a-zA-Z0-9.-]+", ssh_target):
        ssh_target = "nokey@localhost.run"
    return [
        binary,
        "-o",
        "StrictHostKeyChecking=accept-new",
        "-o",
        "ServerAliveInterval=30",
        "-R",
        f"80:{host}:{port}",
        ssh_target,
    ], proc_env


def _write_state(state: dict[str, Any]) -> None:
    _ensure_dirs()
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def run_tunnel(
    provider: str,
    mode: str,
    local_port: int,
    auto_restart: bool = True,
) -> int:
    _ensure_dirs()
    cfg = load_config()
    env = _load_local_env()
    port = validate_port(local_port or int(env.get("WORKSHOP_LOCAL_PORT") or cfg.get("local_port", 3000)))
    local_host = str(cfg.get("local_host", "127.0.0.1"))
    delay = max(2, min(int(cfg.get("restart_delay_seconds", 5)), 60))
    log_path = (LOG_DIR / "tunnel.log").resolve()

    stop_requested = False

    def _handle_sig(_signum: int, _frame: Any) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_sig)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_sig)

    while not stop_requested:
        cmd, proc_env = build_command(provider, mode, local_host, port, env)
        # Never log secret token arguments
        safe_cmd_display = [
            "***" if (i > 0 and cmd[i - 1] == "--token") else arg
            for i, arg in enumerate(cmd)
        ]
        print(f"[Workshop Tunnel] Starting ({provider}/{mode}) -> http://{local_host}:{port}")
        print(f"[Workshop Tunnel] Command: {' '.join(safe_cmd_display)}")

        public_url = ""
        _write_state({
            "status": "starting",
            "provider": provider,
            "mode": mode,
            "local_url": f"http://{local_host}:{port}",
            "public_url": "",
            "pid": os.getpid(),
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })

        with open(log_path, "a", encoding="utf-8", errors="replace") as lf:
            proc = subprocess.Popen(
                cmd,
                cwd=str(TUNNEL_DIR),
                env=proc_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            try:
                assert proc.stdout is not None
                for line in proc.stdout:
                    lf.write(line)
                    lf.flush()
                    if not public_url:
                        m = PUBLIC_URL_RE.search(line)
                        if m:
                            public_url = m.group(0)
                            print(f"\n[Workshop Tunnel] LIVE WORLDWIDE URL: {public_url}\n")
                            _write_state({
                                "status": "online",
                                "provider": provider,
                                "mode": mode,
                                "local_url": f"http://{local_host}:{port}",
                                "public_url": public_url,
                                "pid": proc.pid,
                                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            })
                    if stop_requested:
                        proc.terminate()
                        break
                rc = proc.wait()
            except KeyboardInterrupt:
                stop_requested = True
                proc.terminate()
                rc = proc.wait()

        if stop_requested or not auto_restart:
            _write_state({
                "status": "stopped",
                "provider": provider,
                "mode": mode,
                "local_url": f"http://{local_host}:{port}",
                "public_url": "",
                "pid": 0,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            })
            return rc

        print(f"[Workshop Tunnel] Connection dropped (code {rc}). Reconnecting in {delay}s...")
        time.sleep(delay)

    return 0


def print_status() -> None:
    cfg = load_config()
    print("=== Workshop Worldwide Tunnel Status ===")
    print("Config local origin :", f"http://{cfg.get('local_host')}:{cfg.get('local_port')}")
    print("Configured provider :", cfg.get("provider"), f"(mode: {cfg.get('mode')})")
    for prov in ALLOWED_PROVIDERS:
        b = find_tunnel_binary(prov)
        print(f"Binary [{prov:11s}]:", b or "Not installed")
    if STATE_PATH.is_file():
        print("Last runtime state  :", STATE_PATH.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Workshop CMS Worldwide Publishing Tunnel Manager")
    parser.add_argument("--provider", choices=ALLOWED_PROVIDERS, default=None, help="Tunnel provider")
    parser.add_argument("--mode", choices=("quick", "named"), default=None, help="Cloudflare quick or named domain mode")
    parser.add_argument("--port", type=int, default=None, help="Local Workshop CMS port (default 3000)")
    parser.add_argument("--no-restart", action="store_true", help="Do not auto-reconnect on disconnect")
    parser.add_argument("--install-cloudflared", action="store_true", help="Download cloudflared into Tunnel/bin/")
    parser.add_argument("--status", action="store_true", help="Show tunnel diagnostics and binary availability")
    args = parser.parse_args()

    if args.install_cloudflared:
        dest = install_cloudflared()
        print(f"Installed cloudflared to: {dest}")
        if not args.provider and not args.status:
            return 0

    if args.status:
        print_status()
        return 0

    cfg = load_config()
    provider = args.provider or str(cfg.get("provider", "cloudflare"))
    mode = args.mode or str(cfg.get("mode", "quick"))
    port = args.port or int(cfg.get("local_port", 3000))
    return run_tunnel(provider, mode, port, auto_restart=not args.no_restart)


if __name__ == "__main__":
    raise SystemExit(main())
