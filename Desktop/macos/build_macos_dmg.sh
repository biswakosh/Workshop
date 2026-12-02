#!/usr/bin/env bash
set -euo pipefail

MACOS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
chmod +x "$MACOS_DIR/Workshop CMS.app/Contents/MacOS/WorkshopCMS"
exec python3 "$MACOS_DIR/build_macos_dmg.py"
