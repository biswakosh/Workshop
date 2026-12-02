# Workshop CMS — Worldwide Publishing Tunnel

This folder contains everything needed to publish your locally hosted **Workshop CMS** websites, `public_html` projects, and applications from your personal computer and Wi-Fi connection to the entire world over encrypted HTTPS—without router port forwarding or a static public IP.

## Contents

- `tunnel_manager.py` — Secure Python controller for starting, monitoring, auto-reconnecting, and inspecting Worldwide Tunnels (`cloudflare`, `ngrok`, or `ssh_reverse`).
- `tunnel_config.json` — Local origin, provider, custom domain, and auto-reconnect configuration.
- `cloudflared-config.yml` — Cloudflare Named Tunnel ingress routing (custom domains & subdomains).
- `.env.example` — Environment variable template for optional tunnel tokens (never commit real secrets).
- `publish_worldwide.sh` — One-click Linux/macOS launcher starting Workshop CMS + Worldwide Tunnel.
- `publish_worldwide.bat` — One-click Windows launcher starting Workshop CMS + Worldwide Tunnel.
- `systemd/workshop-tunnel.service` — Linux systemd background auto-start unit.

## Quick Start (Instant Public HTTPS URL)

1. Install `cloudflared` (or let the manager download it cleanly into `Tunnel/bin/`):
   ```bash
   python3 Tunnel/tunnel_manager.py --install-cloudflared
   ```
2. Launch Worldwide Quick Tunnel (generates an instant public `https://*.trycloudflare.com` URL):
   ```bash
   python3 Tunnel/tunnel_manager.py --provider cloudflare --port 3000
   ```
3. Or launch **both** Workshop CMS and the Worldwide Tunnel together:
   - **Linux / macOS:** `./Tunnel/publish_worldwide.sh`
   - **Windows:** `Tunnel\publish_worldwide.bat`

## Custom Domain Publishing (Cloudflare Named Tunnel)

1. Copy `Tunnel/.env.example` to `Tunnel/.env` and set your `CLOUDFLARE_TUNNEL_TOKEN` (from Cloudflare Zero Trust Dashboard → Networks → Tunnels).
2. Run:
   ```bash
   python3 Tunnel/tunnel_manager.py --provider cloudflare --mode named --port 3000
   ```
3. Point your custom domain and wildcard subdomains (`*.yourdomain.com`) in Cloudflare DNS to your tunnel, and manage per-project bindings inside **Workshop Admin → Public html → cPanel & Domain Settings**.
