#!/usr/bin/env bash
set -euo pipefail

MACOS_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$MACOS_DIR/../.." && pwd)"
TARGET_APP="/Applications/Workshop CMS.app"

chmod +x "$MACOS_DIR/Workshop CMS.app/Contents/MacOS/WorkshopCMS"
mkdir -p "$MACOS_DIR/Workshop CMS.app/Contents/Resources/app"
rsync -a --exclude ".git" --exclude "ws-content/*.db*" --exclude "Desktop/*/build" --exclude "Desktop/*/dist" \
  "$ROOT_DIR/" "$MACOS_DIR/Workshop CMS.app/Contents/Resources/app/"

rm -rf "$TARGET_APP"
cp -R "$MACOS_DIR/Workshop CMS.app" "$TARGET_APP"
echo "Installed Workshop CMS to $TARGET_APP"
open "$TARGET_APP"
