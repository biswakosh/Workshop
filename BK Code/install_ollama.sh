#!/bin/sh
# Project-local Ollama installer for Linux (installs into `BK Code/.tools/ollama`)
set -e
BK_DIR="$(cd "$(dirname "$0")" && pwd)"
TOOLS_DIR="$BK_DIR/.tools/ollama"
mkdir -p "$TOOLS_DIR" "$BK_DIR/.models/ollama" "$BK_DIR/.state/ollama"

ARCH="$(uname -m)"
case "$ARCH" in
  x86_64|amd64) FILE="ollama-linux-amd64.tgz" ;;
  aarch64|arm64) FILE="ollama-linux-arm64.tgz" ;;
  *) echo "Unsupported Linux architecture: $ARCH" >&2; exit 1 ;;
esac

URL="https://ollama.com/download/$FILE"
TMP_TGZ="$TOOLS_DIR/$FILE"
echo "Downloading Ollama runtime from $URL ..."
curl -fsSL "$URL" -o "$TMP_TGZ"
tar -xzf "$TMP_TGZ" -C "$TOOLS_DIR"
rm -f "$TMP_TGZ"
if [ -f "$TOOLS_DIR/bin/ollama" ] && [ ! -f "$TOOLS_DIR/ollama" ]; then
  ln -sf "$TOOLS_DIR/bin/ollama" "$TOOLS_DIR/ollama"
fi
chmod +x "$TOOLS_DIR/ollama" 2>/dev/null || chmod +x "$TOOLS_DIR/bin/ollama" 2>/dev/null || true
echo "Ollama installed into $TOOLS_DIR"
