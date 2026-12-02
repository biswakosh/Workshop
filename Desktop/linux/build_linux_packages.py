#!/usr/bin/env python3
"""
Build Linux Desktop Installers inside `Desktop/linux/`:
1. Native 64-bit Linux ELF launcher binary (`workshop-cms`) via `gcc`
2. Real installable Debian/Ubuntu `.deb` package (`workshop-cms_6.9.0_amd64.deb`) via `dpkg-deb`
3. Portable `WorkshopCMS.AppDir` + `WorkshopCMS-x86_64.AppImage` bundle
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

LINUX_DIR = Path(__file__).resolve().parent
ROOT_DIR = LINUX_DIR.parent.parent
APP_VERSION = "6.9.0"

EXCLUDED_TOP = {"Desktop", "node_modules", ".git", "__pycache__"}


def _copy_runtime_tree(dest_app_dir: Path) -> None:
    dest_app_dir.mkdir(parents=True, exist_ok=True)
    base_ignore = shutil.ignore_patterns(
        "__pycache__",
        "*.pyc",
        "*.pyo",
        "*.db",
        "*.db-wal",
        "*.db-shm",
        "*.sqlite",
        "*.sqlite3",
        ".env",
        ".env.*",
        "*.log",
        "node_modules",
    )

    def _filtered_ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set(base_ignore(directory, names))
        rel = Path(directory).resolve()
        if rel == (ROOT_DIR / "Tunnel").resolve():
            ignored.update({"logs", "bin"})
        if rel == (ROOT_DIR / "ws-content").resolve():
            ignored.update({"cache", "tmp", "sessions", "backups", "db-config.json", "db-profiles.json"})
        return ignored

    for item in ROOT_DIR.iterdir():
        if item.name in EXCLUDED_TOP or item.name.startswith("."):
            continue
        dst = dest_app_dir / item.name
        if item.is_dir():
            shutil.copytree(
                item,
                dst,
                dirs_exist_ok=True,
                ignore=_filtered_ignore,
            )
        elif item.is_file():
            if item.suffix in {".db", ".sqlite", ".sqlite3", ".log"} or item.name.startswith(".env"):
                continue
            shutil.copy2(item, dst)
    # Also include workshop_desktop.py cleanly inside Desktop/
    (dest_app_dir / "Desktop").mkdir(exist_ok=True)
    shutil.copy2(ROOT_DIR / "Desktop" / "workshop_desktop.py", dest_app_dir / "Desktop" / "workshop_desktop.py")


def build_native_launcher(out_bin: Path) -> bool:
    gcc = shutil.which("gcc")
    if not gcc:
        return False
    c_src = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    const char *app_root = "/opt/workshop-cms";
    if (getenv("APPDIR") != NULL) {
        static char buf[1024];
        snprintf(buf, sizeof(buf), "%s/usr/share/workshop-cms", getenv("APPDIR"));
        app_root = buf;
    }
    if (argc > 1 && strcmp(argv[1], "--version") == 0) {
        printf("Workshop CMS Desktop 6.9.0 (Founder: Delowar Hossen)\n");
        return 0;
    }
    char script[1280];
    snprintf(script, sizeof(script), "%s/Desktop/workshop_desktop.py", app_root);
    if (access(script, R_OK) != 0) {
        fprintf(stderr, "Workshop CMS desktop launcher missing at %s\n", script);
        return 1;
    }
    if (argc > 1 && strcmp(argv[1], "--worldwide") == 0) {
        execlp("python3", "python3", script, "--worldwide", NULL);
    } else {
        execlp("python3", "python3", script, NULL);
    }
    perror("Failed to execute python3");
    return 1;
}
"""
    with tempfile.TemporaryDirectory() as td:
        src_p = Path(td) / "launcher.c"
        src_p.write_text(c_src, encoding="utf-8")
        subprocess.run([gcc, "-O2", str(src_p), "-o", str(out_bin)], check=True)
    os.chmod(out_bin, 0o755)
    return True


def build_deb(elf_bin: Path, icon_path: Path | None) -> Path | None:
    dpkg_deb = shutil.which("dpkg-deb")
    if not dpkg_deb:
        return None

    stage = LINUX_DIR / "_deb_stage"
    if stage.exists():
        shutil.rmtree(stage)

    try:
        (stage / "DEBIAN").mkdir(parents=True)
        (stage / "usr" / "local" / "bin").mkdir(parents=True)
        (stage / "usr" / "share" / "applications").mkdir(parents=True)
        (stage / "usr" / "share" / "pixmaps").mkdir(parents=True)
        opt_app = stage / "opt" / "workshop-cms"
        _copy_runtime_tree(opt_app)

        shutil.copy2(elf_bin, stage / "usr" / "local" / "bin" / "workshop-cms")
        os.chmod(stage / "usr" / "local" / "bin" / "workshop-cms", 0o755)

        if icon_path and icon_path.is_file():
            shutil.copy2(icon_path, stage / "usr" / "share" / "pixmaps" / "workshop-cms.png")

        (stage / "usr" / "share" / "applications" / "workshop-cms.desktop").write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Workshop CMS\n"
            "Comment=Self-host websites and applications worldwide from your desktop\n"
            "Exec=/usr/local/bin/workshop-cms\n"
            "Icon=workshop-cms\n"
            "Terminal=false\n"
            "Categories=Development;Network;WebDevelopment;\n",
            encoding="utf-8",
        )
        (stage / "DEBIAN" / "control").write_text(
            f"Package: workshop-cms\n"
            f"Version: {APP_VERSION}\n"
            "Section: web\n"
            "Priority: optional\n"
            "Architecture: amd64\n"
            "Depends: python3\n"
            "Maintainer: Delowar Hossen <delowarhossenpathan@gmail.com>\n"
            "Description: Workshop CMS Desktop & Worldwide Publishing Suite\n",
            encoding="utf-8",
        )
        deb_out = LINUX_DIR / f"workshop-cms_{APP_VERSION}_amd64.deb"
        subprocess.run([dpkg_deb, "--build", str(stage), str(deb_out)], check=True)
        return deb_out
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)


def build_appdir_and_appimage(elf_bin: Path, icon_path: Path | None) -> tuple[Path, Path | None]:
    appdir = LINUX_DIR / "WorkshopCMS.AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)

    (appdir / "usr" / "bin").mkdir(parents=True)
    share_dir = appdir / "usr" / "share" / "workshop-cms"
    _copy_runtime_tree(share_dir)
    shutil.copy2(elf_bin, appdir / "usr" / "bin" / "workshop-cms")
    os.chmod(appdir / "usr" / "bin" / "workshop-cms", 0o755)

    if icon_path and icon_path.is_file():
        shutil.copy2(icon_path, appdir / "workshop-cms.png")

    (appdir / "workshop-cms.desktop").write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Workshop CMS\n"
        "Exec=workshop-cms\n"
        "Icon=workshop-cms\n"
        "Categories=Development;Network;\n",
        encoding="utf-8",
    )

    apprun = appdir / "AppRun"
    apprun.write_text(
        '#!/usr/bin/env bash\n'
        'HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        'export APPDIR="$HERE"\n'
        'exec "$HERE/usr/bin/workshop-cms" "$@"\n',
        encoding="utf-8",
    )
    os.chmod(apprun, 0o755)

    appimage_out = LINUX_DIR / f"WorkshopCMS-{APP_VERSION}-x86_64.AppImage"
    appimagetool = shutil.which("appimagetool")
    if appimagetool:
        subprocess.run([appimagetool, str(appdir), str(appimage_out)], check=True)
        return appdir, appimage_out

    # Create a runnable self-extracting AppImage-style archive script when appimagetool is absent
    tar_payload = LINUX_DIR / "_appdir_payload.tar.gz"
    subprocess.run(["tar", "-czf", str(tar_payload), "-C", str(LINUX_DIR), "WorkshopCMS.AppDir"], check=True)
    header = (
        "#!/usr/bin/env bash\n"
        "set -e\n"
        'EXTRACT_DIR="${TMPDIR:-/tmp}/workshop-cms-appimage"\n'
        'mkdir -p "$EXTRACT_DIR"\n'
        'SKIP=$(awk \'/^__ARCHIVE_BELOW__/ {print NR + 1; exit 0; }\' "$0")\n'
        'tail -n+"$SKIP" "$0" | tar -xz -C "$EXTRACT_DIR"\n'
        'exec "$EXTRACT_DIR/WorkshopCMS.AppDir/AppRun" "$@"\n'
        "__ARCHIVE_BELOW__\n"
    ).encode("utf-8")
    appimage_out.write_bytes(header + tar_payload.read_bytes())
    os.chmod(appimage_out, 0o755)
    tar_payload.unlink(missing_ok=True)
    return appdir, appimage_out


def main() -> int:
    icon_src = ROOT_DIR / "public" / "assets" / "aistudio" / "workshop_ms_8a71a585.png"
    elf_bin = LINUX_DIR / "workshop-cms"
    if not build_native_launcher(elf_bin):
        print("Warning: gcc not found; skipping native ELF compilation.")
        return 1

    deb_out = build_deb(elf_bin, icon_src if icon_src.is_file() else None)
    appdir, appimage_out = build_appdir_and_appimage(elf_bin, icon_src if icon_src.is_file() else None)
    print(f"Built ELF binary : {elf_bin}")
    if deb_out:
        print(f"Built .deb pkg   : {deb_out}")
    print(f"Built AppDir     : {appdir}")
    if appimage_out:
        print(f"Built AppImage   : {appimage_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
