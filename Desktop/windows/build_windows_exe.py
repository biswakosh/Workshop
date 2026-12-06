#!/usr/bin/env python3
"""
Build self-contained 64-bit Windows binaries using official MinGW-w64 (`x86_64-w64-mingw32-gcc`)
and NSIS (`makensis`) inside `Desktop/windows/` and `Desktop/`:
1. `WorkshopCMS.exe` — Native Win64 GUI Launcher for Workshop CMS (`Desktop\\workshop_desktop.py`)
2. `BKCode.exe` — Native Win64 GUI Launcher for BKCode Crash-Proof Offline AI Studio (`Desktop\\ai_studio_desktop.py`)
3. `Workshop-CMS-Setup-6.9.0-x64.exe` — Complete NSIS Setup Installer for Workshop CMS
4. `BKCode-Setup-6.9.0-x64.exe` — Complete NSIS Setup Installer for BKCode AI Studio (placed in `Desktop/` & `Desktop/windows/`)
"""

from __future__ import annotations

import shutil
import struct
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

WIN_DIR = Path(__file__).resolve().parent
DESKTOP_DIR = WIN_DIR.parent
ROOT_DIR = DESKTOP_DIR.parent
APP_VERSION = "6.9.0"

PY_EMBED_URL = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip"
PY_EMBED_CACHE = Path(tempfile.gettempdir()) / "workshop_python_3.12.8_embed_amd64.zip"
WHEELS_CACHE_DIR = Path(tempfile.gettempdir()) / "workshop_win_wheels"


def generate_ico() -> Path | None:
    png_path = ROOT_DIR / "public" / "assets" / "aistudio" / "workshop_ms_8a71a585.png"
    ico_path = WIN_DIR / "workshop.ico"
    if not png_path.is_file():
        return ico_path if ico_path.is_file() else None
    png_bytes = png_path.read_bytes()
    if len(png_bytes) < 24 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        return ico_path if ico_path.is_file() else None
    w, h = struct.unpack(">II", png_bytes[16:24])
    bw = 0 if w >= 256 else w
    bh = 0 if h >= 256 else h
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", bw, bh, 0, 0, 1, 32, len(png_bytes), 22)
    ico_path.write_bytes(header + entry + png_bytes)
    return ico_path


LAUNCHER_C_TEMPLATE = r"""
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <shlwapi.h>
#include <stdio.h>

static int is_valid_python(const WCHAR *path) {
    if (!path || !path[0]) return 0;
    if (StrStrIW(path, L"\\WindowsApps\\") != NULL) return 0;
    DWORD attr = GetFileAttributesW(path);
    return (attr != INVALID_FILE_ATTRIBUTES) && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}

static int find_python(const WCHAR *workDir, const WCHAR *exeDir, WCHAR *outPath, DWORD outCap) {
    static const WCHAR *subCandidates[] = {
        L"\\python\\pythonw.exe",
        L"\\python\\python.exe",
        NULL
    };
    for (int i = 0; subCandidates[i]; i++) {
        _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s%s", workDir, subCandidates[i]);
        if (is_valid_python(outPath)) return 1;
        _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s%s", exeDir, subCandidates[i]);
        if (is_valid_python(outPath)) return 1;
    }

    WCHAR localApp[MAX_PATH] = {0};
    if (GetEnvironmentVariableW(L"LOCALAPPDATA", localApp, MAX_PATH) > 0) {
        static const WCHAR *pyVers[] = {
            L"Python313", L"Python312", L"Python311", L"Python310", L"Python39", NULL
        };
        for (int v = 0; pyVers[v]; v++) {
            _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s\\Programs\\Python\\%s\\pythonw.exe", localApp, pyVers[v]);
            if (is_valid_python(outPath)) return 1;
            _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s\\Programs\\Python\\%s\\python.exe", localApp, pyVers[v]);
            if (is_valid_python(outPath)) return 1;
        }
    }

    static const WCHAR *sysCandidates[] = {
        L"C:\\Program Files\\Python313\\pythonw.exe",
        L"C:\\Program Files\\Python312\\pythonw.exe",
        L"C:\\Program Files\\Python311\\pythonw.exe",
        L"C:\\Program Files\\Python310\\pythonw.exe",
        L"C:\\Python312\\pythonw.exe",
        L"C:\\Python311\\pythonw.exe",
        L"C:\\Python310\\pythonw.exe",
        NULL
    };
    for (int i = 0; sysCandidates[i]; i++) {
        _snwprintf_s(outPath, outCap, _TRUNCATE, L"%s", sysCandidates[i]);
        if (is_valid_python(outPath)) return 1;
    }

    static const WCHAR *pathNames[] = {
        L"pythonw.exe", L"python.exe", L"pyw.exe", L"py.exe", NULL
    };
    for (int i = 0; pathNames[i]; i++) {
        if (SearchPathW(NULL, pathNames[i], NULL, outCap, outPath, NULL) > 0) {
            if (is_valid_python(outPath)) return 1;
        }
    }

    outPath[0] = 0;
    return 0;
}

int WINAPI wWinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPWSTR lpCmdLine, int nCmdShow) {
    (void)hInstance; (void)hPrevInstance; (void)lpCmdLine; (void)nCmdShow;

    WCHAR exeDir[MAX_PATH] = {0};
    GetModuleFileNameW(NULL, exeDir, MAX_PATH);
    PathRemoveFileSpecW(exeDir);

    WCHAR scriptPath[MAX_PATH] = {0};
    WCHAR workDir[MAX_PATH] = {0};

    // 1. Installed layout: <exeDir>\Desktop\<script>
    _snwprintf_s(scriptPath, MAX_PATH, _TRUNCATE, L"%s\\__SCRIPT_REL__", exeDir);
    if (PathFileExistsW(scriptPath)) {
        _snwprintf_s(workDir, MAX_PATH, _TRUNCATE, L"%s", exeDir);
    } else {
        // 2. Placed inside Desktop\: <exeDir>\..\Desktop\<script>
        WCHAR parentOne[MAX_PATH] = {0};
        _snwprintf_s(parentOne, MAX_PATH, _TRUNCATE, L"%s", exeDir);
        PathRemoveFileSpecW(parentOne);
        _snwprintf_s(scriptPath, MAX_PATH, _TRUNCATE, L"%s\\__SCRIPT_REL__", parentOne);
        if (PathFileExistsW(scriptPath)) {
            _snwprintf_s(workDir, MAX_PATH, _TRUNCATE, L"%s", parentOne);
        } else {
            // 3. Repo layout: <exeDir>\..\..\Desktop\<script>
            WCHAR repoRoot[MAX_PATH] = {0};
            _snwprintf_s(repoRoot, MAX_PATH, _TRUNCATE, L"%s", parentOne);
            PathRemoveFileSpecW(repoRoot);
            _snwprintf_s(scriptPath, MAX_PATH, _TRUNCATE, L"%s\\__SCRIPT_REL__", repoRoot);
            if (PathFileExistsW(scriptPath)) {
                _snwprintf_s(workDir, MAX_PATH, _TRUNCATE, L"%s", repoRoot);
            } else {
                // 4. Fallback: %LOCALAPPDATA%\WorkshopCMS\Desktop\<script>
                WCHAR appData[MAX_PATH] = {0};
                if (GetEnvironmentVariableW(L"LOCALAPPDATA", appData, MAX_PATH) > 0) {
                    _snwprintf_s(workDir, MAX_PATH, _TRUNCATE, L"%s\\WorkshopCMS", appData);
                    _snwprintf_s(scriptPath, MAX_PATH, _TRUNCATE, L"%s\\__SCRIPT_REL__", workDir);
                }
            }
        }
    }

    if (!PathFileExistsW(scriptPath)) {
        MessageBoxW(
            NULL,
            L"__APP_TITLE__ runner script was not found.\nPlease run __SETUP_EXE__ to install __APP_TITLE__.",
            L"__APP_TITLE__",
            MB_OK | MB_ICONERROR
        );
        return 1;
    }

    WCHAR pyExe[MAX_PATH] = {0};
    if (!find_python(workDir, exeDir, pyExe, MAX_PATH)) {
        int ans = MessageBoxW(
            NULL,
            L"Python 3 was not found on this computer.\n\n"
            L"Use __SETUP_EXE__ (includes Python automatically), or click YES to open python.org downloads.",
            L"__APP_TITLE__ — Python Required",
            MB_YESNO | MB_ICONINFORMATION
        );
        if (ans == IDYES) {
            ShellExecuteW(NULL, L"open", L"https://www.python.org/downloads/", NULL, NULL, SW_SHOWNORMAL);
        }
        return 1;
    }

    WCHAR cmdLine[1536] = {0};
    const WCHAR *fname = PathFindFileNameW(pyExe);
    if (_wcsicmp(fname, L"py.exe") == 0 || _wcsicmp(fname, L"pyw.exe") == 0) {
        _snwprintf_s(cmdLine, 1536, _TRUNCATE, L"\"%s\" -3 \"%s\"", pyExe, scriptPath);
    } else {
        _snwprintf_s(cmdLine, 1536, _TRUNCATE, L"\"%s\" \"%s\"", pyExe, scriptPath);
    }

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));

    if (CreateProcessW(pyExe, cmdLine, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, workDir, &si, &pi)) {
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
        return 0;
    }

    DWORD errCode = GetLastError();
    WCHAR errBuf[512] = {0};
    _snwprintf_s(
        errBuf, 512, _TRUNCATE,
        L"Failed to start __APP_TITLE__ (Windows error %lu).\nPython: %s\nScript: %s",
        errCode, pyExe, scriptPath
    );
    MessageBoxW(NULL, errBuf, L"__APP_TITLE__", MB_OK | MB_ICONERROR);
    return 1;
}
"""


def _render_launcher_c(script_rel_win: str, app_title: str, setup_exe_name: str) -> str:
    c_rel = script_rel_win.replace("\\", "\\\\")
    return (
        LAUNCHER_C_TEMPLATE
        .replace("__SCRIPT_REL__", c_rel)
        .replace("__APP_TITLE__", app_title)
        .replace("__SETUP_EXE__", setup_exe_name)
    )


def _compile_win_exe(
    td_p: Path,
    tag: str,
    c_code: str,
    exe_out: Path,
    ico_path: Path | None,
    mingw_gcc: str,
    windres: str,
) -> None:
    c_file = td_p / f"{tag}.c"
    rc_file = td_p / f"{tag}.rc"
    res_obj = td_p / f"{tag}.res"
    c_file.write_text(c_code, encoding="utf-8")
    if ico_path and ico_path.is_file():
        rc_file.write_text(f'1 ICON "{ico_path.resolve().as_posix()}"\n', encoding="utf-8")
    else:
        rc_file.write_text('1 ICON "workshop.ico"\n', encoding="utf-8")
    subprocess.run([windres, str(rc_file), "-O", "coff", "-o", str(res_obj)], check=True)
    subprocess.run(
        [
            mingw_gcc,
            "-O2",
            "-mwindows",
            "-municode",
            str(c_file),
            str(res_obj),
            "-o",
            str(exe_out),
            "-lshlwapi",
            "-lcomctl32",
            "-lshell32",
            "-static-libgcc",
        ],
        check=True,
    )
    print(f"Compiled native Windows GUI .exe : {exe_out} ({exe_out.stat().st_size} bytes)")


def _bundle_database_drivers(dest_py_dir: Path) -> None:
    WHEELS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    whls = list(WHEELS_CACHE_DIR.glob("*.whl"))
    if not whls:
        try:
            print("[Windows Builder] Fetching Windows database driver wheels (pymysql, pg8000, pymssql, oracledb)...")
            subprocess.run([
                "pip3", "download",
                "--only-binary=:all:",
                "--platform=win_amd64",
                "--python-version=312",
                "--dest", str(WHEELS_CACHE_DIR),
                "pymysql", "pg8000", "scramp", "pymssql", "oracledb"
            ], check=True, stdout=subprocess.DEVNULL)
            whls = list(WHEELS_CACHE_DIR.glob("*.whl"))
        except Exception as exc:
            print(f"[Windows Builder] Warning: could not download wheels: {exc}")

    site_pkgs = dest_py_dir / "Lib" / "site-packages"
    site_pkgs.mkdir(parents=True, exist_ok=True)
    for whl in whls:
        try:
            with zipfile.ZipFile(whl, "r") as zf:
                zf.extractall(site_pkgs)
        except Exception as exc:
            print(f"[Windows Builder] Warning extracting {whl.name}: {exc}")


def _ensure_embeddable_python(dest_py_dir: Path) -> bool:
    try:
        if not PY_EMBED_CACHE.is_file() or PY_EMBED_CACHE.stat().st_size < 5_000_000:
            print("[Windows Builder] Fetching official Python 3.12.8 Windows x64 runtime...")
            urllib.request.urlretrieve(PY_EMBED_URL, str(PY_EMBED_CACHE))
        dest_py_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(PY_EMBED_CACHE, "r") as zf:
            zf.extractall(dest_py_dir)
        _bundle_database_drivers(dest_py_dir)
        pth_file = dest_py_dir / "python312._pth"
        if pth_file.is_file():
            lines = [ln.strip() for ln in pth_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
            for item in ("Lib\\site-packages", ".."):
                if item not in lines:
                    lines.append(item)
            pth_file.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
        return (dest_py_dir / "pythonw.exe").is_file() and (dest_py_dir / "python.exe").is_file()
    except Exception as exc:
        print(f"[Windows Builder] Warning: could not bundle embeddable Python ({exc}).")
        return False


def _stage_clean_runtime(stage_dir: Path) -> None:
    excluded_top = {"node_modules", ".git", "__pycache__", ".pytest_cache"}
    base_ignore = shutil.ignore_patterns(
        "__pycache__",
        "*.pyc",
        "*.pyo",
        "*.db",
        "*.db-wal",
        "*.db-shm",
        "*.sqlite",
        "*.sqlite3",
        "*.log",
        ".env",
        ".env.*",
        "node_modules",
        "*Setup*.exe",
    )

    def _filtered_ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set(base_ignore(directory, names))
        rel = Path(directory).resolve()
        if rel == (ROOT_DIR / "Tunnel").resolve():
            ignored.update({"logs", "bin"})
        if rel == (ROOT_DIR / "ws-content").resolve():
            ignored.update({"cache", "tmp", "sessions", "backups", "db-config.json", "db-profiles.json"})
        if rel == DESKTOP_DIR.resolve():
            ignored.update({"linux", "macos", "BKCode.exe", "WorkshopCMS.exe", "AIStudio.exe"})
        if rel == WIN_DIR.resolve():
            ignored.update({
                "dist", "build",
                "Workshop-CMS-Setup-6.9.0-x64.exe",
                "Workshop-CMS-NSIS-Setup-x64.exe",
                "BKCode-Setup-6.9.0-x64.exe",
                "BKCode.exe",
                "WorkshopCMS.exe",
            })
        return ignored

    for item in ROOT_DIR.iterdir():
        if item.name in excluded_top or item.name.startswith("."):
            continue
        dst = stage_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True, ignore=_filtered_ignore)
        elif item.is_file():
            if item.suffix in {".db", ".sqlite", ".sqlite3", ".log"} or item.name.startswith(".env"):
                continue
            shutil.copy2(item, dst)


def _build_nsis_installer(
    makensis: str,
    td_p: Path,
    stage_dir: Path,
    ico_path: Path | None,
    out_exe: Path,
    app_name: str,
    primary_exe: str,
    primary_shortcut: str,
    extra_shortcut: tuple[str, str] | None = None,
) -> None:
    nsi_file = td_p / f"{primary_exe.replace('.', '_')}.nsi"
    ico_line = f'Icon "{ico_path.resolve()}"' if (ico_path and ico_path.is_file()) else ""
    extra_sm = (
        f'  CreateShortCut "$SMPROGRAMS\\{app_name}\\{extra_shortcut[0]}.lnk" "$INSTDIR\\{extra_shortcut[1]}" "" "$INSTDIR\\workshop.ico"\n'
        if extra_shortcut
        else ""
    )
    nsi_file.write_text(
        f"""Unicode True
Name "{app_name} {APP_VERSION}"
OutFile "{out_exe.resolve()}"
InstallDir "$LOCALAPPDATA\\WorkshopCMS"
RequestExecutionLevel user
{ico_line}

Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Section "Install {app_name}"
  ExecWait `powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Get-Process | Where-Object {{ $$_.Path -and $$_.Path.StartsWith('$INSTDIR', [System.StringComparison]::OrdinalIgnoreCase) }} | Stop-Process -Force -ErrorAction SilentlyContinue"`
  Sleep 400
  SetOutPath "$INSTDIR"
  File /r "{stage_dir.resolve()}/*"
  WriteUninstaller "$INSTDIR\\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\\{app_name}"
  CreateShortCut "$SMPROGRAMS\\{app_name}\\{primary_shortcut}.lnk" "$INSTDIR\\{primary_exe}" "" "$INSTDIR\\workshop.ico"
{extra_sm}  CreateShortCut "$SMPROGRAMS\\{app_name}\\Uninstall.lnk" "$INSTDIR\\Uninstall.exe"
  CreateShortCut "$DESKTOP\\{primary_shortcut}.lnk" "$INSTDIR\\{primary_exe}" "" "$INSTDIR\\workshop.ico"
  Exec '"$INSTDIR\\{primary_exe}"'
SectionEnd

Section "Uninstall"
  ExecWait `powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "Get-Process | Where-Object {{ $$_.Path -and $$_.Path.StartsWith('$INSTDIR', [System.StringComparison]::OrdinalIgnoreCase) }} | Stop-Process -Force -ErrorAction SilentlyContinue"`
  Sleep 400
  Delete "$DESKTOP\\{primary_shortcut}.lnk"
  RMDir /r "$SMPROGRAMS\\{app_name}"
  RMDir /r "$INSTDIR"
SectionEnd
""",
        encoding="utf-8",
    )
    subprocess.run([makensis, "-V2", str(nsi_file)], check=True)
    print(f"Built self-contained NSIS setup  : {out_exe} ({out_exe.stat().st_size} bytes)")


def main() -> int:
    ico_path = generate_ico()
    mingw_gcc = shutil.which("x86_64-w64-mingw32-gcc")
    windres = shutil.which("x86_64-w64-mingw32-windres")
    makensis = shutil.which("makensis")

    if not mingw_gcc or not windres:
        print("Error: MinGW-w64 cross-compiler (x86_64-w64-mingw32-gcc / windres) not found.")
        return 1

    ws_exe_win = WIN_DIR / "WorkshopCMS.exe"
    ws_setup_win = WIN_DIR / f"Workshop-CMS-Setup-{APP_VERSION}-x64.exe"

    bk_exe_win = WIN_DIR / "BKCode.exe"
    bk_exe_desk = DESKTOP_DIR / "BKCode.exe"
    bk_setup_win = WIN_DIR / f"BKCode-Setup-{APP_VERSION}-x64.exe"
    bk_setup_desk = DESKTOP_DIR / f"BKCode-Setup-{APP_VERSION}-x64.exe"

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)

        # 1. Compile WorkshopCMS.exe
        ws_c = _render_launcher_c(r"Desktop\workshop_desktop.py", "Workshop CMS", ws_setup_win.name)
        _compile_win_exe(td_p, "workshop_launcher", ws_c, ws_exe_win, ico_path, mingw_gcc, windres)

        # 2. Compile BKCode.exe (standalone AI Studio crash recovery & local coding agent)
        bk_c = _render_launcher_c(r"Desktop\ai_studio_desktop.py", "BKCode", bk_setup_win.name)
        _compile_win_exe(td_p, "bkcode_launcher", bk_c, bk_exe_win, ico_path, mingw_gcc, windres)
        shutil.copy2(bk_exe_win, bk_exe_desk)
        print(f"Copied BKCode.exe launcher       : {bk_exe_desk}")

        if makensis:
            stage_dir = td_p / "stage"
            stage_dir.mkdir(parents=True)
            _stage_clean_runtime(stage_dir)
            shutil.copy2(ws_exe_win, stage_dir / "WorkshopCMS.exe")
            shutil.copy2(bk_exe_win, stage_dir / "BKCode.exe")
            if ico_path and ico_path.is_file():
                shutil.copy2(ico_path, stage_dir / "workshop.ico")

            has_py = _ensure_embeddable_python(stage_dir / "python")
            print(f"Bundled Windows Python 3.12 runtime: {has_py}")

            # 3. Build Workshop-CMS-Setup-6.9.0-x64.exe
            _build_nsis_installer(
                makensis, td_p, stage_dir, ico_path, ws_setup_win,
                app_name="Workshop CMS",
                primary_exe="WorkshopCMS.exe",
                primary_shortcut="Workshop CMS",
                extra_shortcut=("BKCode", "BKCode.exe"),
            )

            # 4. Build BKCode-Setup-6.9.0-x64.exe (also copied directly inside Desktop/)
            _build_nsis_installer(
                makensis, td_p, stage_dir, ico_path, bk_setup_win,
                app_name="BKCode",
                primary_exe="BKCode.exe",
                primary_shortcut="BKCode",
                extra_shortcut=("Workshop CMS", "WorkshopCMS.exe"),
            )
            shutil.copy2(bk_setup_win, bk_setup_desk)
            print(f"Copied BKCode setup installer    : {bk_setup_desk}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
