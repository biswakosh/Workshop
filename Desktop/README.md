# Workshop CMS — Cross-Platform Desktop Installers

This folder contains the complete desktop application launcher and OS installer packaging suite for running **Workshop CMS** directly on personal computers (**Windows**, **macOS**, and **Linux**).

## Folder Layout

- `workshop_desktop.py` — Cross-platform Desktop Application & Self-Hosting Launcher (starts the local Workshop CMS server, manages hard-disk storage, opens the dashboard, and connects to `Tunnel/` for worldwide publishing).
- `build_all.py` — Unified builder that generates desktop packages inside `windows/`, `macos/`, and `linux/`.
- `windows/` — Self-contained NSIS Windows 64-bit installer (`Workshop-CMS-Setup-6.9.0-x64.exe`, includes bundled Python 3.12 runtime) and native launcher (`WorkshopCMS.exe`), plus 1-click batch scripts (`Workshop-CMS-Installer.bat`, `Workshop-CMS-Launch.bat`, `install_windows.bat`, `install_windows.ps1`).
- `macos/` — Ready-to-install Apple Disk Image (`Workshop-CMS-6.9.0-macOS.dmg`), self-contained `Workshop CMS.app` bundle, and packagers (`build_macos_dmg.py`, `build_macos_dmg.sh`, `workshop_macos.spec`, `install_macos.command`).
- `linux/` — Ready-to-install Debian/Ubuntu `.deb` (`workshop-cms_6.9.0_amd64.deb`), portable `WorkshopCMS-6.9.0-x86_64.AppImage`, native ELF binary (`workshop-cms`), `WorkshopCMS.AppDir`, and packagers (`build_linux_packages.py`, `install_linux.sh`).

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
