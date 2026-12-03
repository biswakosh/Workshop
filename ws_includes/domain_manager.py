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
import re
import socket
from typing import Any
from urllib.parse import urlparse

from ws_includes.db import get_option

DOMAIN_REGISTRARS: dict[str, dict[str, str]] = {
    "cloudflare": {
        "label": "Cloudflare DNS",
        "tip": "Add an A or CNAME record in Cloudflare Dashboard -> DNS -> Records. You may keep Proxy (orange cloud) ON with SSL/TLS set to Full.",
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


def detect_server_target() -> dict[str, str]:
    site_url = str(get_option("siteurl", "http://localhost:3000")).strip()
    parsed = urlparse(site_url)
    target_host = (parsed.hostname or "localhost").lower()
    server_ip = ""
    try:
        if target_host not in ("localhost", "127.0.0.1", "0.0.0.0"):
            infos = socket.getaddrinfo(target_host, None)
            for info in infos:
                cand = info[4][0].split("%")[0]
                ip_obj = ipaddress.ip_address(cand)
                if ip_obj.version == 4 and not ip_obj.is_loopback:
                    server_ip = cand
                    break
    except Exception:
        pass
    if not server_ip:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(0.3)
            sock.connect(("8.8.8.8", 80))
            local_ip = sock.getsockname()[0]
            sock.close()
            if local_ip and not local_ip.startswith("127."):
                server_ip = local_ip
        except Exception:
            server_ip = ""
    return {
        "target_host": target_host,
        "server_ip": server_ip or "<YOUR_SERVER_PUBLIC_IP>",
        "site_url": site_url,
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
    cname_target = (
        srv["target_host"]
        if srv["target_host"] not in ("localhost", "127.0.0.1", "0.0.0.0")
        else root_domain
    )

    records: list[dict[str, str]] = []
    if record_name == "@":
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

    return {
        "host": host,
        "registrar_key": reg_key,
        "registrar_label": reg_info["label"],
        "tip": reg_info["tip"],
        "records": records,
        "verify_token": tok,
    }


def check_domain_dns_status(host: str) -> dict[str, Any]:
    clean = normalize_hostname(host)
    if not clean:
        return {"ok": False, "status": "invalid", "ips": [], "message": "Invalid hostname."}
    if clean == "localhost" or clean.endswith((".localhost", ".local")):
        return {
            "ok": True,
            "status": "local_preview",
            "ips": ["127.0.0.1"],
            "message": f"Local/Preview subdomain '{clean}' ready immediately via Workshop Host router and preview URL.",
        }
    try:
        infos = socket.getaddrinfo(clean, None)
        ips = sorted({info[4][0].split("%")[0] for info in infos})
        return {
            "ok": bool(ips),
            "status": "resolved",
            "ips": ips,
            "message": f"DNS resolved '{clean}' -> {', '.join(ips[:4])}",
        }
    except socket.gaierror:
        return {
            "ok": False,
            "status": "pending",
            "ips": [],
            "message": f"DNS not resolving yet for '{clean}'. Add the registrar DNS records and retry, or use Preview URL right now.",
        }
