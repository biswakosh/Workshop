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

import ipaddress

TUNNEL_DIR = Path(__file__).resolve().parent
BIN_DIR = (TUNNEL_DIR / "bin").resolve()
LOG_DIR = (TUNNEL_DIR / "logs").resolve()
CONFIG_PATH = (TUNNEL_DIR / "tunnel_config.json").resolve()
STATE_PATH = (TUNNEL_DIR / "logs" / "tunnel_state.json").resolve()
ENV_PATH = (TUNNEL_DIR / ".env").resolve()
FRPC_TOML_PATH = (TUNNEL_DIR / "frpc.toml").resolve()

ALLOWED_PROVIDERS = ("frp", "cloudflare", "ngrok", "ssh_reverse")
DOMAIN_RE = re.compile(r"^(?:[a-zA-Z0-9-]{1,63}\.)+[a-zA-Z]{2,24}$")
PUBLIC_URL_RE = re.compile(r"https://[a-zA-Z0-9.-]+\.(?:trycloudflare\.com|ngrok-free\.app|ngrok\.io|lhr\.life)")
FRP_VER = "0.61.1"

CLOUDFLARED_RELEASE_URLS = {
    ("Linux", "x86_64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
    ("Linux", "aarch64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64",
    ("Darwin", "arm64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-arm64.tgz",
    ("Darwin", "x86_64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-amd64.tgz",
    ("Windows", "AMD64"): "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe",
}

FRP_RELEASE_URLS = {
    ("Linux", "x86_64"): f"https://github.com/fatedier/frp/releases/download/v{FRP_VER}/frp_{FRP_VER}_linux_amd64.tar.gz",
    ("Linux", "aarch64"): f"https://github.com/fatedier/frp/releases/download/v{FRP_VER}/frp_{FRP_VER}_linux_arm64.tar.gz",
    ("Darwin", "arm64"): f"https://github.com/fatedier/frp/releases/download/v{FRP_VER}/frp_{FRP_VER}_darwin_arm64.tar.gz",
    ("Darwin", "x86_64"): f"https://github.com/fatedier/frp/releases/download/v{FRP_VER}/frp_{FRP_VER}_darwin_amd64.tar.gz",
    ("Windows", "AMD64"): f"https://github.com/fatedier/frp/releases/download/v{FRP_VER}/frp_{FRP_VER}_windows_amd64.zip",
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


def _is_valid_public_relay_target(raw_addr: str) -> bool:
    addr = str(raw_addr or "").strip()
    if not addr or any(ch in addr for ch in ("\n", "\r", "\"", "'", ";", " ", "\\")):
        return False
    try:
        ip_obj = ipaddress.ip_address(addr)
        return (
            ip_obj.version == 4
            and not ip_obj.is_private
            and not ip_obj.is_loopback
            and not ip_obj.is_link_local
            and not ip_obj.is_reserved
            and not ip_obj.is_multicast
            and not ip_obj.is_unspecified
        )
    except ValueError:
        return bool(DOMAIN_RE.fullmatch(addr))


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
    p = int(port)
    if not (1 <= p <= 65535):
        raise ValueError(f"Port must be between 1 and 65535 (got {port}).")
    return p


def find_tunnel_binary(provider: str) -> str | None:
    if provider == "cloudflare":
        names = ["cloudflared.exe", "cloudflared"] if platform.system() == "Windows" else ["cloudflared"]
    elif provider == "frp":
        names = ["frpc.exe", "frpc"] if platform.system() == "Windows" else ["frpc"]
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


def install_frpc() -> Path:
    _ensure_dirs()
    sys_name = platform.system()
    arch = platform.machine()
    if arch in ("x86_64", "amd64", "AMD64"):
        arch_key = "AMD64" if sys_name == "Windows" else "x86_64"
    elif arch in ("arm64", "aarch64"):
        arch_key = "arm64" if sys_name == "Darwin" else "aarch64"
    else:
        arch_key = arch

    url = FRP_RELEASE_URLS.get((sys_name, arch_key))
    if not url:
        raise RuntimeError(f"Unsupported OS/architecture for frpc auto-download: {sys_name}/{arch}")

    if url.endswith(".zip"):
        import zipfile
        zip_path = BIN_DIR / "frp.zip"
        urllib.request.urlretrieve(url, str(zip_path))
        dest = BIN_DIR / "frpc.exe"
        with zipfile.ZipFile(zip_path, "r") as zf:
            for name in zf.namelist():
                if name.endswith("/frpc.exe") or name == "frpc.exe":
                    dest.write_bytes(zf.read(name))
                    break
        zip_path.unlink(missing_ok=True)
        return dest

    import tarfile
    tgz_path = BIN_DIR / "frp.tar.gz"
    urllib.request.urlretrieve(url, str(tgz_path))
    dest = BIN_DIR / "frpc"
    with tarfile.open(tgz_path, "r:gz") as tf:
        for m in tf.getmembers():
            if (m.name.endswith("/frpc") or m.name == "frpc") and m.isfile():
                data = tf.extractfile(m)
                if data:
                    dest.write_bytes(data.read())
                    os.chmod(dest, 0o755)
                    break
    tgz_path.unlink(missing_ok=True)
    if not dest.is_file():
        raise RuntimeError("Could not extract frpc binary from release archive.")
    return dest


def write_frpc_toml(
    server_addr: str,
    server_port: int = 7000,
    auth_token: str = "",
    local_port: int = 3000,
    custom_domains: list[str] | None = None,
) -> Path:
    if not _is_valid_public_relay_target(server_addr):
        raise ValueError("Relay Server Address must be a valid public IPv4 or domain name (private IPs are blocked).")
    s_port = validate_port(server_port)
    l_port = validate_port(local_port)
    clean_tok = str(auth_token or "").strip()
    if any(ch in clean_tok for ch in ("\n", "\r", "\"", "'")):
        raise ValueError("Invalid characters in FRP token.")

    valid_domains = []
    for d in (custom_domains or []):
        dom = str(d or "").strip().lower()
        if DOMAIN_RE.fullmatch(dom) and dom not in valid_domains:
            valid_domains.append(dom)

    lines = [
        f'serverAddr = "{server_addr.strip()}"',
        f"serverPort = {s_port}",
    ]
    if clean_tok:
        lines.extend([
            'auth.method = "token"',
            f'auth.token = "{clean_tok}"',
        ])

    if valid_domains:
        dom_toml = ", ".join(f'"{d}"' for d in valid_domains)
        lines.extend([
            "",
            "[[proxies]]",
            'name = "workshop_web_http"',
            'type = "http"',
            'localIP = "127.0.0.1"',
            f"localPort = {l_port}",
            f"customDomains = [{dom_toml}]",
        ])
    else:
        lines.extend([
            "",
            "[[proxies]]",
            'name = "workshop_web_tcp"',
            'type = "tcp"',
            'localIP = "127.0.0.1"',
            f"localPort = {l_port}",
            "remotePort = 8080",
        ])

    _ensure_dirs()
    FRPC_TOML_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(FRPC_TOML_PATH, 0o600)
    except Exception:
        pass
    return FRPC_TOML_PATH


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
        hint = "--install-frp" if provider == "frp" else "--install-cloudflared"
        raise FileNotFoundError(
            f"'{provider}' binary not found. Install it or run with {hint}."
        )

    proc_env = dict(env)
    if provider == "frp":
        srv_addr = proc_env.get("WORKSHOP_FRP_SERVER", "").strip()
        srv_port = int(proc_env.get("WORKSHOP_FRP_PORT") or 7000)
        tok = proc_env.get("WORKSHOP_FRP_TOKEN", "").strip()
        doms_raw = proc_env.get("WORKSHOP_PUBLIC_DOMAIN", "")
        doms = [d.strip() for d in doms_raw.split(",") if d.strip()]
        if srv_addr:
            cfg_path = write_frpc_toml(srv_addr, srv_port, tok, port, doms)
        elif FRPC_TOML_PATH.is_file():
            cfg_path = FRPC_TOML_PATH
        else:
            raise RuntimeError("Set WORKSHOP_FRP_SERVER in Tunnel/.env or Admin -> Public IPv4 Relay.")
        return [binary, "-c", str(cfg_path)], proc_env

    if provider == "cloudflare":
        if mode == "named":
            token = proc_env.get("CLOUDFLARE_TUNNEL_TOKEN", "").strip()
            if token:
                return [binary, "tunnel", "--no-autoupdate", "--protocol", "http2", "run", "--token", token], proc_env
            cfg_yml = TUNNEL_DIR / "cloudflared-config.yml"
            if cfg_yml.is_file():
                return [binary, "tunnel", "--no-autoupdate", "--protocol", "http2", "--config", str(cfg_yml), "run"], proc_env
            raise RuntimeError("Set CLOUDFLARE_TUNNEL_TOKEN in Tunnel/.env or environment for named mode.")
        return [binary, "tunnel", "--no-autoupdate", "--protocol", "http2", "--url", f"http://{host}:{port}"], proc_env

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
                        elif provider == "frp" and "start proxy success" in line.lower():
                            srv_ip = proc_env.get("WORKSHOP_FRP_SERVER", "").strip()
                            public_url = f"http://{srv_ip}" if srv_ip else "frp-relay-online"
                            print(f"\n[Workshop Tunnel] FRP PUBLIC IPv4 RELAY ONLINE: {srv_ip}\n")
                            _write_state({
                                "status": "online",
                                "provider": "frp",
                                "mode": "relay",
                                "local_url": f"http://{local_host}:{port}",
                                "public_url": public_url,
                                "public_ip": srv_ip,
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
    parser.add_argument("--install-frp", action="store_true", help="Download frpc Public IPv4 relay client into Tunnel/bin/")
    parser.add_argument("--status", action="store_true", help="Show tunnel diagnostics and binary availability")
    args = parser.parse_args()

    if args.install_cloudflared:
        dest = install_cloudflared()
        print(f"Installed cloudflared to: {dest}")
        if not args.provider and not args.status and not args.install_frp:
            return 0

    if args.install_frp:
        dest = install_frpc()
        print(f"Installed frpc to: {dest}")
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
