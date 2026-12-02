#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PORT="${WORKSHOP_LOCAL_PORT:-3000}"

echo "=== Workshop CMS — Starting Local Server + Worldwide Tunnel ==="

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required."
  exit 1
fi

cd "$ROOT_DIR"
python3 manage.py runserver "127.0.0.1:${PORT}" >/tmp/workshop_cms_server.log 2>&1 &
SERVER_PID=$!

cleanup() {
  echo ""
  echo "Shutting down Workshop CMS server (PID $SERVER_PID)..."
  kill "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 1.5
echo "Local Workshop CMS running at http://127.0.0.1:${PORT}/"
echo "Starting Worldwide Tunnel..."
python3 "$SCRIPT_DIR/tunnel_manager.py" --port "$PORT"
