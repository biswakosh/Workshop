# Workshop CMS — Cross-Platform Desktop Installers

This folder contains the complete desktop application launcher and OS installer packaging suite for running **Workshop CMS** directly on personal computers (**Windows**, **macOS**, and **Linux**).

## Folder Layout

- `BKCode.exe` & `windows/BKCode.exe` — Native Win64 standalone launcher for **BKCode AI Studio**. Launches even when `Workshop CMS` server crashes, audits Python syntax / JSON configs, fixes bugs, and restores healthy server state.
- `BKCode-Setup-6.9.0-x64.exe` & `windows/BKCode-Setup-6.9.0-x64.exe` — Self-contained Windows 64-bit installer bundling Python 3.12 embeddable runtime, desktop/start menu shortcuts, and crash recovery tooling.
- `ai_studio_desktop.py` — 100% Python Standard Library standalone AI Studio & Crash Recovery HTTP server running on `http://127.0.0.1:3035/`.
- `workshop_desktop.py` — Cross-platform Desktop Application & Self-Hosting Launcher for Workshop CMS (`http://127.0.0.1:3000/`).
- `build_all.py` — Unified builder that generates desktop packages inside `windows/`, `macos/`, and `linux/`.
- `windows/` — Contains `BKCode.exe`, `BKCode-Setup-6.9.0-x64.exe`, `WorkshopCMS.exe`, and `Workshop-CMS-Setup-6.9.0-x64.exe`.
- `macos/` — Ready-to-install Apple Disk Image (`Workshop-CMS-6.9.0-macOS.dmg`), self-contained `Workshop CMS.app` bundle, and packagers.
- `linux/` — Ready-to-install Debian/Ubuntu `.deb` (`workshop-cms_6.9.0_amd64.deb`), portable `WorkshopCMS-6.9.0-x86_64.AppImage`, and native ELF binary.

## Running BKCode AI Studio Desktop Directly

```bash
# Launch Standalone Crash-Proof BKCode AI Studio on http://127.0.0.1:3035/
python3 Desktop/ai_studio_desktop.py
```

## Running Workshop CMS Desktop Directly

```bash
python3 Desktop/workshop_desktop.py
```

Or launch with the Worldwide Publishing Tunnel enabled simultaneously:

```bash
python3 Desktop/workshop_desktop.py --worldwide
```

## Building Native Packages

- **Linux (`.deb` + `AppDir` + native launcher binary):**
  ```bash
  python3 Desktop/linux/build_linux_packages.py
  ```
- **Windows (`.exe` portable + setup installer):**
  Run on Windows with Python + PyInstaller + Inno Setup or NSIS:
  ```bat
  python Desktop\windows\build_windows_exe.py
  ```
- **macOS (`.app` + Apple `.dmg` disk image):**
  Run on macOS:
  ```bash
  ./Desktop/macos/build_macos_dmg.sh
  ```
- **Build everything supported on the current host:**
  ```bash
  python3 Desktop/build_all.py
  ```
