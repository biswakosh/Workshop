#!/usr/bin/env python3
"""
Workshop CMS — Unified Desktop OS Package Builder (`Desktop/build_all.py`).

Generates setup bundles & native packages strictly inside `Desktop/`:
- `Desktop/linux/`   -> Native ELF binary, Debian `.deb`, and `WorkshopCMS.AppDir` / `.AppImage`
- `Desktop/windows/` -> PyInstaller `.spec`, Inno Setup `.iss`, NSIS `.nsi`, and `.exe` build scripts
- `Desktop/macos/`   -> Universal `.app` bundle + `.dmg` Apple Disk Image packager
"""

from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path

DESKTOP_DIR = Path(__file__).resolve().parent


def main() -> int:
    sys_name = platform.system()
    print(f"[Desktop Builder] Host OS: {sys_name} ({platform.machine()})")

    linux_builder = DESKTOP_DIR / "linux" / "build_linux_packages.py"
    if sys_name == "Linux" and linux_builder.is_file():
        print("[Desktop Builder] Building Linux .deb & AppDir/AppImage packages...")
        subprocess.run([sys.executable, str(linux_builder)], cwd=str(DESKTOP_DIR.parent), check=True)

    win_builder = DESKTOP_DIR / "windows" / "build_windows_exe.py"
    if win_builder.is_file():
        print("[Desktop Builder] Building Windows .exe setup & launcher...")
        subprocess.run([sys.executable, str(win_builder)], cwd=str(DESKTOP_DIR.parent), check=True)

    mac_builder = DESKTOP_DIR / "macos" / "build_macos_dmg.py"
    if mac_builder.is_file():
        print("[Desktop Builder] Building macOS .app & .dmg disk image...")
        subprocess.run([sys.executable, str(mac_builder)], cwd=str(DESKTOP_DIR.parent), check=True)

    print("[Desktop Builder] Completed packaging inside Desktop/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
