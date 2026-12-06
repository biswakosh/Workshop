"""
Workshop Universal Domain Registrar & DNS Setup Helper (`ws_includes/domain_manager.py`).

Provides DNS setup records, registrar-specific instructions (Cloudflare, Namecheap,
GoDaddy, Hostinger, Porkbun, AWS Route 53, DigitalOcean, Custom Registrar), ownership
verification TXT tokens, and passive DNS resolution checks for both Studio Apps and
`public_html` Hosted Folders.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import ws_config
from ws_includes.db import get_option, update_option

DOMAIN_REGISTRARS: dict[str, dict[str, str]] = {
    "cloudflare": {
        "label": "Cloudflare DNS",
        "tip": "If running on a VPS or connected via Public IPv4 Relay (frp), add an A record pointing to that Public IPv4. If running behind container NAT without a Public IPv4 (where internal IPs like 169.254.x.x are rejected by Cloudflare Error 1002), connect a Public IPv4 Relay (frp) or Cloudflare Tunnel CNAME.",
    },
    "namecheap": {
        "label": "Namecheap",
        "tip": "Open Namecheap -> Domain List -> Manage -> Advanced DNS. Use '@' for root domains or only the subdomain label (e.g. 'app') for subdomains.",
    },
    "godaddy": {
        "label": "GoDaddy",
        "tip": "Open GoDaddy -> My Products -> DNS -> DNS Management. Add an A record pointing to the server IP or CNAME for subdomains.",
    },
    "hostinger": {
        "label": "Hostinger",
        "tip": "Open Hostinger hPanel -> Domains -> DNS / Nameservers -> Manage DNS Records and add the A / CNAME / TXT entries below.",
    },
    "porkbun": {
        "label": "Porkbun",
        "tip": "Open Porkbun -> Domain Management -> DNS -> Edit. Supports ALIAS/ANAME or A records at root and CNAME for subdomains.",
    },
    "route53": {
        "label": "AWS Route 53",
        "tip": "Open AWS Route 53 -> Hosted Zones -> Create Record (Simple Routing) for A / CNAME and TXT records.",
    },
    "digitalocean": {
        "label": "DigitalOcean DNS",
        "tip": "Open DigitalOcean -> Networking -> Domains -> Select domain and add A, CNAME, and TXT records.",
    },
    "custom": {
        "label": "Other Registrar / cPanel DNS",
        "tip": "Open your domain provider's DNS Zone Editor (Squarespace, Dynadot, Spaceship, cPanel, local hosts, etc.) and add the records below.",
    },
}

_EGRESS_CACHE: dict[str, Any] = {"ip": "", "checked_at": 0.0}


def _is_public_ipv4(raw_ip: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(str(raw_ip or "").split("%")[0].strip())
        return (
            ip_obj.version == 4
            and not ip_obj.is_private
            and not ip_obj.is_loopback
            and not ip_obj.is_link_local
            and not ip_obj.is_reserved
            and not ip_obj.is_multicast
            and not ip_obj.is_unspecified
        )
    except Exception:
        return False


def _is_non_routable_ip(raw_ip: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(str(raw_ip or "").split("%")[0].strip())
        return (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        )
    except Exception:
        return False


def _get_local_iface_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.3)
        sock.connect(("8.8.8.8", 80))
        local_ip = sock.getsockname()[0]
        sock.close()
        return local_ip
    except Exception:
        return ""


def probe_egress_ipv4(force_refresh: bool = False) -> str:
    now = time.time()
    if not force_refresh and _EGRESS_CACHE["ip"] and (now - float(_EGRESS_CACHE["checked_at"])) < 120:
        return str(_EGRESS_CACHE["ip"])
    for url in ("https://api.ipify.org", "https://ipv4.icanhazip.com"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Workshop-CMS/1.0"})
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                cand = resp.read(64).decode("utf-8", errors="ignore").strip()
                if _is_public_ipv4(cand):
                    _EGRESS_CACHE["ip"] = cand
                    _EGRESS_CACHE["checked_at"] = now
                    return cand
        except Exception:
            continue
    return str(_EGRESS_CACHE["ip"] or "")


def _tunnel_dir() -> Path:
    return (ws_config.BASE_DIR / "Tunnel").resolve()


def _tunnel_env_path() -> Path:
    return (_tunnel_dir() / ".env").resolve()


def _read_tunnel_env() -> dict[str, str]:
    p = _tunnel_env_path()
    out: dict[str, str] = {}
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _write_tunnel_env(updates: dict[str, str]) -> None:
    p = _tunnel_env_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    cur = _read_tunnel_env()
    for k, v in updates.items():
        if "\n" in str(v) or "\r" in str(v):
            continue
        cur[k] = str(v)
    lines = [f"{k}={v}" for k, v in cur.items() if k]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass


def _is_pid_running(pid: int) -> bool:
    if pid <= 0 or pid == os.getpid():
        return False
    stat_file = Path(f"/proc/{pid}/stat")
    if stat_file.is_file():
        try:
            raw_stat = stat_file.read_text(encoding="utf-8", errors="ignore")
            rparen = raw_stat.rfind(")")
            if rparen != -1:
                state_ch = raw_stat[rparen + 2 : rparen + 3]
                if state_ch == "Z":
                    return False
        except Exception:
            pass
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def get_frp_relay_status() -> dict[str, Any]:
    relay_ip = str(get_option("ws_frp_relay_ip", "") or "").strip()
    try:
        relay_port = int(get_option("ws_frp_relay_port", 7000) or 7000)
    except Exception:
        relay_port = 7000
    env_map = _read_tunnel_env()
    has_token = bool((env_map.get("WORKSHOP_FRP_TOKEN") or os.environ.get("WORKSHOP_FRP_TOKEN") or "").strip())

    bin_dir = _tunnel_dir() / "bin"
    frpc_installed = (bin_dir / "frpc").is_file() or (bin_dir / "frpc.exe").is_file()

    state_file = _tunnel_dir() / "logs" / "tunnel_state.json"
    state: dict[str, Any] = {}
    if state_file.is_file():
        try:
            raw = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                state = raw
        except Exception:
            pass

    pid = int(state.get("pid", 0) or 0)
    provider = str(state.get("provider", ""))
    running = bool(provider == "frp" and pid and _is_pid_running(pid))
    return {
        "relay_ip": relay_ip if _is_public_ipv4(relay_ip) else "",
        "relay_port": relay_port,
        "has_token": has_token,
        "frpc_installed": frpc_installed,
        "running": running,
        "status": "online" if (running and state.get("status") == "online") else ("starting" if running else "stopped"),
        "pid": pid if running else 0,
        "public_url": str(state.get("public_url", "")),
    }


def save_frp_relay_config(
    relay_ip: str,
    relay_port: int | str = 7000,
    relay_token: str = "",
    custom_domains: list[str] | None = None,
) -> tuple[bool, str]:
    clean_ip = str(relay_ip or "").strip()
    if clean_ip and not _is_public_ipv4(clean_ip):
        return False, "Relay Server IP must be a valid Public IPv4 address (private/link-local IPs like 169.254.x.x or 192.168.x.x are blocked)."
    try:
        port_num = int(relay_port or 7000)
        if not (1 <= port_num <= 65535):
            raise ValueError()
    except Exception:
        return False, "Relay control port must be between 1 and 65535 (default 7000)."

    clean_tok = str(relay_token or "").strip()
    if clean_tok and any(ch in clean_tok for ch in ("\n", "\r", "\"", "'", ";")):
        return False, "Relay token contains invalid characters."

    update_option("ws_frp_relay_ip", clean_ip)
    update_option("ws_frp_relay_port", port_num)

    env_updates: dict[str, str] = {
        "WORKSHOP_FRP_SERVER": clean_ip,
        "WORKSHOP_FRP_PORT": str(port_num),
    }
    if clean_tok:
        env_updates["WORKSHOP_FRP_TOKEN"] = clean_tok
    if custom_domains is not None:
        env_updates["WORKSHOP_PUBLIC_DOMAIN"] = ",".join(
            normalize_hostname(d) for d in custom_domains if is_valid_hostname(normalize_hostname(d))
        )
    _write_tunnel_env(env_updates)

    if not clean_ip:
        return True, "Cleared frp Public IPv4 Relay address."
    return True, f"Saved frp Public IPv4 Relay ({clean_ip}:{port_num}). DNS A records now target {clean_ip}."


def install_frp_relay_binary() -> tuple[bool, str]:
    mgr = _tunnel_dir() / "tunnel_manager.py"
    if not mgr.is_file():
        return False, "Tunnel manager script not found."
    try:
        proc = subprocess.run(
            [sys.executable, str(mgr), "--install-frp"],
            cwd=str(ws_config.BASE_DIR),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode == 0:
            return True, (proc.stdout or "Installed frpc Public IPv4 relay client.").strip()
        return False, (proc.stderr or proc.stdout or "Failed to install frpc.").strip()
    except Exception as exc:
        return False, f"Failed to install frpc: {exc}"


def start_frp_relay(custom_domains: list[str] | None = None) -> tuple[bool, str]:
    st = get_frp_relay_status()
    relay_ip = st["relay_ip"]
    if not relay_ip or not _is_public_ipv4(relay_ip):
        return False, "Configure a valid Public IPv4 Relay server address before starting the relay."

    if not st["frpc_installed"]:
        ok_inst, msg_inst = install_frp_relay_binary()
        if not ok_inst:
            return False, msg_inst

    if custom_domains is not None:
        _write_tunnel_env({
            "WORKSHOP_PUBLIC_DOMAIN": ",".join(
                normalize_hostname(d) for d in custom_domains if is_valid_hostname(normalize_hostname(d))
            )
        })

    stop_frp_relay()

    mgr = _tunnel_dir() / "tunnel_manager.py"
    log_dir = _tunnel_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    runner_log = log_dir / "frp_runner.log"
    try:
        with open(runner_log, "ab") as lf:
            proc = subprocess.Popen(
                [sys.executable, str(mgr), "--provider", "frp", "--port", "3000"],
                cwd=str(ws_config.BASE_DIR),
                stdout=lf,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        time.sleep(1.2)
        if proc.poll() is not None:
            tail = runner_log.read_text(encoding="utf-8", errors="ignore")[-400:]
            return False, f"frp relay exited immediately: {tail or 'check Tunnel/logs/tunnel.log'}"
        return True, f"Started Public IPv4 Relay (frpc PID {proc.pid}) -> {relay_ip}."
    except Exception as exc:
        return False, f"Could not start frp relay: {exc}"


def stop_frp_relay() -> tuple[bool, str]:
    state_file = _tunnel_dir() / "logs" / "tunnel_state.json"
    if state_file.is_file():
        try:
            raw = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw.get("provider") == "frp":
                pid = int(raw.get("pid", 0) or 0)
                if pid and _is_pid_running(pid):
                    import signal
                    try:
                        os.killpg(os.getpgid(pid), signal.SIGTERM)
                    except Exception:
                        try:
                            os.kill(pid, signal.SIGTERM)
                        except Exception:
                            pass
                raw["status"] = "stopped"
                raw["pid"] = 0
                state_file.write_text(json.dumps(raw, indent=2), encoding="utf-8")
        except Exception:
            pass
    return True, "Stopped frp Public IPv4 Relay."


def check_public_ipv4_reachability(
    candidate_ip: str = "",
    ports: tuple[int, ...] = (80, 443, 3000),
    refresh_egress: bool = True,
) -> dict[str, Any]:
    """
    Inspect internal interface IP vs real Public IPv4 and test external TCP port reachability.
    Strictly validates public IPv4 before probing any network socket (SSRF-safe).
    """
    local_ip = _get_local_iface_ip()
    local_is_private = _is_non_routable_ip(local_ip) if local_ip else True
    egress_ip = probe_egress_ipv4(force_refresh=refresh_egress)

    manual_ip = str(get_option("ws_public_server_ip", "") or "").strip()
    relay = get_frp_relay_status()
    relay_ip = relay["relay_ip"]

    target_ip = ""
    if candidate_ip and _is_public_ipv4(candidate_ip):
        target_ip = candidate_ip.strip()
    elif relay_ip and _is_public_ipv4(relay_ip):
        target_ip = relay_ip
    elif manual_ip and _is_public_ipv4(manual_ip):
        target_ip = manual_ip
    elif _is_public_ipv4(local_ip):
        target_ip = local_ip
    elif egress_ip and _is_public_ipv4(egress_ip):
        target_ip = egress_ip

    probe_ports: list[int] = [int(p) for p in ports if 1 <= int(p) <= 65535]
    relay_port = int(relay.get("relay_port") or 7000)
    if relay_ip and _is_public_ipv4(relay_ip) and ports and relay_port not in probe_ports:
        probe_ports.append(relay_port)

    port_results: dict[int, bool] = {}
    if target_ip and _is_public_ipv4(target_ip):
        for p_int in probe_ports:
            try:
                with socket.create_connection((target_ip, p_int), timeout=1.2):
                    port_results[p_int] = True
            except OSError:
                port_results[p_int] = False

    inbound_web_open = bool(port_results.get(80) or port_results.get(443))
    relay_port_open = bool(port_results.get(relay_port)) if port_results else False

    if relay_ip and _is_public_ipv4(relay_ip):
        mode = "frp_relay"
        effective_dns_ip = relay_ip
        if relay["running"] and relay["status"] == "online":
            summary = f"Public IPv4 Relay is ONLINE via {relay_ip}:{relay_port}. Cloudflare/DNS A records can point directly to {relay_ip}."
        elif port_results and not relay_port_open:
            summary = (
                f"Relay IP {relay_ip} has control port {relay_port} CLOSED/unreachable and frp is Stopped. "
                f"Do not use Google/Cloudflare proxy IPs here—enter your own Linux VPS Public IPv4 running frps (sudo bash Tunnel/frps-relay-setup.sh)."
            )
        elif port_results and relay_port_open:
            summary = f"Relay server {relay_ip}:{relay_port} is reachable! Enter your auth token and click 'Start Public IPv4 Relay'."
        else:
            summary = f"Public IPv4 Relay configured ({relay_ip}:{relay_port}). Click 'Test Public IPv4 & Ports' and 'Start Public IPv4 Relay'."
        inbound_ready = bool(relay["running"] or relay_port_open)
    elif _is_public_ipv4(manual_ip) and (inbound_web_open or not local_is_private):
        mode = "direct_public_ipv4"
        effective_dns_ip = manual_ip
        inbound_ready = inbound_web_open
        summary = f"Direct Public IPv4 active ({manual_ip})."
    elif _is_public_ipv4(local_ip) and inbound_web_open:
        mode = "direct_public_ipv4"
        effective_dns_ip = local_ip
        inbound_ready = True
        summary = f"Server has a directly reachable Public IPv4 ({local_ip})."
    else:
        mode = "nat_needs_relay"
        effective_dns_ip = manual_ip if _is_public_ipv4(manual_ip) else ""
        inbound_ready = False
        if local_is_private and egress_ip:
            summary = (
                f"Local interface IP is private/link-local ({local_ip or 'unknown'}) behind NAT (outbound NAT IP: {egress_ip}, inbound ports 80/443 closed). "
                "Cloudflare rejects private IPs (Error 1002) and blocks closed NAT IPs (Error 522). Connect an frp Public IPv4 Relay below or enable router/ISP port forwarding."
            )
        else:
            summary = "No directly reachable Public IPv4 detected yet. Configure an frp Public IPv4 Relay or enter your VPS Public IPv4."

    is_ok = bool(effective_dns_ip) and (mode != "frp_relay" or not port_results or inbound_ready)
    return {
        "ok": is_ok,
        "mode": mode,
        "local_ip": local_ip or "127.0.0.1",
        "local_ip_is_private": local_is_private,
        "egress_ip": egress_ip,
        "relay_ip": relay_ip,
        "manual_ip": manual_ip if _is_public_ipv4(manual_ip) else "",
        "effective_dns_ip": effective_dns_ip,
        "ports": port_results,
        "inbound_ready": inbound_ready,
        "summary": summary,
    }


def normalize_hostname(raw: str) -> str:
    val = str(raw or "").strip().lower()
    if "://" in val:
        parsed = urlparse(val)
        val = (parsed.hostname or "").lower()
    else:
        val = val.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        if ":" in val:
            val = val.split(":", 1)[0]
    return val.strip().strip(".")


def is_valid_hostname(host: str) -> bool:
    if not host or len(host) > 253:
        return False
    if host == "localhost" or host.endswith(".localhost"):
        labels = host.split(".")
        return all(bool(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", lb)) for lb in labels)
    if "." not in host:
        return False
    labels = host.split(".")
    return all(bool(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", lb)) for lb in labels)


def normalize_registrar(raw: str) -> str:
    key = str(raw or "custom").strip().lower()
    return key if key in DOMAIN_REGISTRARS else "custom"


def generate_verify_token(host: str) -> str:
    digest = hashlib.sha256(f"workshop-dns:{host}".encode("utf-8")).hexdigest()[:16]
    return f"ws-verify={digest}"


def detect_server_target() -> dict[str, Any]:
    site_url = str(get_option("siteurl", "http://localhost:3000")).strip()
    parsed = urlparse(site_url)
    target_host = (parsed.hostname or "localhost").lower()

    override_ip = str(get_option("ws_public_server_ip", "") or "").strip()
    relay_ip = str(get_option("ws_frp_relay_ip", "") or "").strip()
    tunnel_target = str(get_option("ws_cloudflare_tunnel_target", "") or "").strip()

    is_container_preview = target_host.endswith(".run.app") or target_host in ("localhost", "127.0.0.1", "0.0.0.0")
    local_iface_ip = _get_local_iface_ip()

    if _is_public_ipv4(relay_ip):
        return {
            "target_host": target_host,
            "server_ip": relay_ip,
            "site_url": site_url,
            "requires_tunnel": False,
            "tunnel_target": tunnel_target,
            "ip_source": "frp_relay",
        }

    if _is_public_ipv4(override_ip):
        return {
            "target_host": target_host,
            "server_ip": override_ip,
            "site_url": site_url,
            "requires_tunnel": False,
            "tunnel_target": tunnel_target,
            "ip_source": "manual_public_ip",
        }

    server_ip = ""
    if not is_container_preview:
        try:
            infos = socket.getaddrinfo(target_host, None)
            for info in infos:
                cand = info[4][0].split("%")[0]
                if _is_public_ipv4(cand):
                    server_ip = cand
                    break
        except Exception:
            pass

    if not server_ip and _is_public_ipv4(local_iface_ip):
        server_ip = local_iface_ip

    requires_tunnel = bool(is_container_preview or not server_ip)
    return {
        "target_host": target_host,
        "server_ip": server_ip or "<CONFIGURE_PUBLIC_IPV4_RELAY_OR_VPS_IP>",
        "site_url": site_url,
        "requires_tunnel": requires_tunnel,
        "tunnel_target": tunnel_target or "<TUNNEL_UUID>.cfargotunnel.com",
        "ip_source": "direct" if server_ip else "nat_private",
    }


def _split_host_label(fqdn: str) -> tuple[str, str]:
    parts = fqdn.split(".")
    if len(parts) <= 2:
        return "@", fqdn
    # Heuristic for multi-part TLDs like .com.bd / .co.uk
    if len(parts) == 3 and len(parts[-1]) == 2 and parts[-2] in ("com", "co", "org", "net", "edu", "gov"):
        return "@", fqdn
    return parts[0], ".".join(parts[1:])


def generate_dns_setup_guide(host: str, registrar: str = "custom", verify_token: str = "") -> dict[str, Any]:
    reg_key = normalize_registrar(registrar)
    reg_info = DOMAIN_REGISTRARS[reg_key]
    srv = detect_server_target()
    record_name, root_domain = _split_host_label(host)
    tok = verify_token or generate_verify_token(host)
    requires_tunnel = bool(srv.get("requires_tunnel"))
    tunnel_cname = str(srv.get("tunnel_target") or "<TUNNEL_UUID>.cfargotunnel.com")
    cname_target = (
        srv["target_host"]
        if srv["target_host"] not in ("localhost", "127.0.0.1", "0.0.0.0") and not srv["target_host"].endswith(".run.app")
        else root_domain
    )

    records: list[dict[str, str]] = []
    if requires_tunnel:
        records.append({
            "type": "A (Relay / VPS)",
            "host": record_name,
            "value": srv["server_ip"],
            "ttl": "Auto / 300",
        })
        records.append({
            "type": "CNAME (Tunnel)",
            "host": record_name,
            "value": tunnel_cname,
            "ttl": "Auto / Proxied",
        })
        if record_name == "@":
            records.append({
                "type": "CNAME (www)",
                "host": "www",
                "value": host,
                "ttl": "Auto / Proxied",
            })
    elif record_name == "@":
        records.append({
            "type": "A",
            "host": "@",
            "value": srv["server_ip"],
            "ttl": "Auto / 300",
        })
        records.append({
            "type": "CNAME",
            "host": "www",
            "value": host,
            "ttl": "Auto / 300",
        })
    else:
        records.append({
            "type": "CNAME",
            "host": record_name,
            "value": cname_target,
            "ttl": "Auto / 300",
        })
        records.append({
            "type": "A (Alt)",
            "host": record_name,
            "value": srv["server_ip"],
            "ttl": "Auto / 300",
        })

    txt_host = "_workshop-verify" if record_name == "@" else f"_workshop-verify.{record_name}"
    records.append({
        "type": "TXT",
        "host": txt_host,
        "value": tok,
        "ttl": "Auto / 300",
    })

    tip = reg_info["tip"]
    if srv.get("ip_source") == "frp_relay":
        tip = (
            f"Public IPv4 Relay (frp) is active at {srv['server_ip']}. Point your A records in {reg_info['label']} directly to {srv['server_ip']} "
            "(private IPs like 169.254.x.x are never used)."
        )
    elif requires_tunnel:
        tip = (
            "This server is currently behind private NAT / container networking (internal IPs like 169.254.x.x are blocked by Cloudflare Error 1002). "
            "Configure an frp Public IPv4 Relay or enter your VPS Public IPv4 in Settings below so A records point to a real Public IPv4."
        )

    return {
        "host": host,
        "registrar_key": reg_key,
        "registrar_label": reg_info["label"],
        "tip": tip,
        "records": records,
        "verify_token": tok,
        "requires_tunnel": requires_tunnel,
        "server_ip": srv["server_ip"],
    }


def check_domain_dns_status(host: str) -> dict[str, Any]:
    clean = normalize_hostname(host)
    if not clean or not is_valid_hostname(clean):
        return {
            "ok": False,
            "status": "invalid",
            "ips": [],
            "message": f"Invalid or malformed domain name '{host}'. Please enter a valid FQDN (e.g. biswakosh.com or app.biswakosh.com).",
        }
    if clean == "localhost" or clean.endswith((".localhost", ".local", ".test", ".example")):
        return {
            "ok": True,
            "status": "local_preview",
            "ips": ["127.0.0.1"],
            "message": f"Development/Local domain '{clean}' is bound and ready for testing.",
        }
    try:
        infos = socket.getaddrinfo(clean, 80, proto=socket.IPPROTO_TCP)
        ips = sorted({info[4][0].split("%")[0] for info in infos})
        if not ips:
            raise socket.gaierror("No IP addresses found")
        bad_ips = [ip for ip in ips if _is_non_routable_ip(ip)]
        if bad_ips:
            return {
                "ok": False,
                "status": "private_ip",
                "ips": ips,
                "message": (
                    f"Domain '{clean}' resolves to private/link-local IP ({', '.join(bad_ips)}). "
                    "Cloudflare blocks private IPs (Error 1002). Replace the A record with your frp Public IPv4 Relay or VPS Public IPv4."
                ),
            }
        return {
            "ok": True,
            "status": "resolved",
            "ips": ips,
            "message": f"DNS resolves '{clean}' -> {', '.join(ips[:4])}. Note: if using Cloudflare Proxy and seeing Error 522, verify your frp Public IPv4 Relay or origin ports 80/443 are reachable.",
        }
    except Exception:
        # Fallback to allow custom TLDs or domains whose DNS is still propagating
        return {
            "ok": True,
            "status": "propagating",
            "ips": [],
            "message": f"Domain '{clean}' is registered in BiswaKosh. DNS lookup is pending propagation (or using custom nameservers); virtual host routing is active.",
        }
