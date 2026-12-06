#!/usr/bin/env bash
# Workshop CMS — Public IPv4 Relay Server Setup (frps)
# Run this on any Linux VPS (Ubuntu/Debian) with a Static Public IPv4
# to route incoming HTTP (80) / HTTPS (443) traffic to your local server over frp.
set -euo pipefail

FRP_VER="0.61.1"
ARCH="$(uname -m)"
case "$ARCH" in
  x86_64|amd64) FRP_ARCH="amd64" ;;
  aarch64|arm64) FRP_ARCH="arm64" ;;
  *) echo "Unsupported architecture: $ARCH"; exit 1 ;;
esac

WORK_DIR="/opt/workshop-relay"
mkdir -p "$WORK_DIR"
cd "$WORK_DIR"

TARBALL="frp_${FRP_VER}_linux_${FRP_ARCH}.tar.gz"
URL="https://github.com/fatedier/frp/releases/download/v${FRP_VER}/${TARBALL}"

echo "[1/3] Downloading frps v${FRP_VER} (${FRP_ARCH})..."
curl -fsSL "$URL" -o "$TARBALL"
tar -xzf "$TARBALL"
cp "frp_${FRP_VER}_linux_${FRP_ARCH}/frps" "$WORK_DIR/frps"
chmod +x "$WORK_DIR/frps"
rm -rf "$TARBALL" "frp_${FRP_VER}_linux_${FRP_ARCH}"

TOKEN="${WORKSHOP_FRP_TOKEN:-$(tr -dc 'A-Za-z0-9' </dev/urandom | head -c 32 || echo 'change-this-strong-token-now')}"

cat > "$WORK_DIR/frps.toml" <<EOF
bindPort = 7000
vhostHTTPPort = 80
vhostHTTPSPort = 443
auth.method = "token"
auth.token = "${TOKEN}"
EOF
chmod 600 "$WORK_DIR/frps.toml"

if command -v systemctl >/dev/null 2>&1; then
  cat > /etc/systemd/system/workshop-frps.service <<EOF
[Unit]
Description=Workshop Public IPv4 Relay (frps)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$WORK_DIR
ExecStart=$WORK_DIR/frps -c $WORK_DIR/frps.toml
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --now workshop-frps
fi

PUB_IP="$(curl -fsS --max-time 3 https://api.ipify.org || echo '<THIS_SERVER_PUBLIC_IP>')"
echo ""
echo "[3/3] Public IPv4 Relay (frps) is ready!"
echo "  Relay Public IPv4 : $PUB_IP"
echo "  Relay Control Port: 7000 (open TCP 80, 443, 7000 in firewall)"
echo "  Auth Token        : $TOKEN"
echo ""
echo "Enter this IPv4, port 7000, and token in Workshop Admin -> Public html -> cPanel & Domains -> Public IPv4 Bridge."
