# -*- mode: python ; coding: utf-8 -*-
# PyInstaller specification for building Workshop CMS.app (Universal macOS Apple Silicon + Intel)

import os
from pathlib import Path

ROOT_DIR = Path(os.path.abspath(SPECPATH)).parent.parent

datas = [
    (str(ROOT_DIR / "manage.py"), "."),
    (str(ROOT_DIR / "workshop"), "workshop"),
    (str(ROOT_DIR / "ws_includes"), "ws_includes"),
    (str(ROOT_DIR / "ws_compat"), "ws_compat"),
    (str(ROOT_DIR / "ws_admin"), "ws_admin"),
    (str(ROOT_DIR / "public"), "public"),
    (str(ROOT_DIR / "Tunnel"), "Tunnel"),
]

a = Analysis(
    [str(ROOT_DIR / "Desktop" / "workshop_desktop.py")],
    pathex=[str(ROOT_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=["sqlite3", "tkinter", "http.server", "ws_admin.views", "ws_compat.public_html_runtime"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="WorkshopCMS",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    target_arch="universal2",
)

coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="WorkshopCMS")

app = BUNDLE(
    coll,
    name="Workshop CMS.app",
    bundle_identifier="org.workshopcms.desktop",
    version="6.9.0",
)
