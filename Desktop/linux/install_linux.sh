#!/usr/bin/env bash
set -euo pipefail

LINUX_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEB_FILE="$(ls "$LINUX_DIR"/workshop-cms_*.deb 2>/dev/null | head -n 1 || true)"

if [[ -n "$DEB_FILE" ]] && command -v dpkg >/dev/null 2>&1 && [[ "$(id -u)" -eq 0 ]]; then
  dpkg -i "$DEB_FILE" || apt-get install -f -y
  echo "Installed $DEB_FILE cleanly."
elif [[ -x "$LINUX_DIR/WorkshopCMS.AppDir/AppRun" ]]; then
  echo "Launching portable AppDir..."
  exec "$LINUX_DIR/WorkshopCMS.AppDir/AppRun" "$@"
else
  python3 "$LINUX_DIR/build_linux_packages.py"
fi
