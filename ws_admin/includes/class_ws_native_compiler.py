"""
Workshop Enterprise Native Binary & Mobile APK Cross-Compiler (`ws_admin/includes/class_ws_native_compiler.py`).

Compiles real, runnable, installable OS packages directly on the Workshop server:
- Windows 64-bit native GUI executable (.exe) via x86_64-w64-mingw32-gcc + embedded .ico resource via windres
- Windows Setup Installer (.exe) via NSIS (makensis)
- Android signed & zipaligned APK (.apk) via aapt + javac + dalvik-exchange + zipalign + apksigner
- Linux 64-bit native ELF executable + Debian/Ubuntu (.deb) package via gcc + dpkg-deb
- macOS mountable .dmg disk image containing .app bundle via genisoimage
"""

import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import ws_config

ANDROID_JAR_PATH = "/usr/lib/android-sdk/platforms/android-23/android.jar"


def _c_wide_str(val: str) -> str:
    """Safely escape a string for embedding inside a C L\"...\" literal."""
    cleaned = (val or "").replace("\x00", "")
    out = []
    for ch in cleaned:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 32 or ord(ch) > 126:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    return 'L"' + "".join(out) + '"'


def _c_utf8_str(val: str) -> str:
    """Safely escape a string for embedding inside a C \"...\" literal."""
    return json.dumps((val or "").replace("\x00", ""))


def _java_str(val: str) -> str:
    """Safely escape a string for embedding inside a Java \"...\" literal."""
    return json.dumps((val or "").replace("\x00", ""))


def _nsis_str(val: str) -> str:
    """Safely sanitize text used inside NSIS script attributes."""
    return re.sub(r'["$\r\n`]', "", (val or "Workshop Enterprise")).strip() or "Workshop Enterprise"


def _png_to_ico(png_bytes: bytes) -> bytes:
    """Wrap a PNG image in a valid Windows ICO container (supported by Vista/Win7/Win10/Win11)."""
    if len(png_bytes) < 24 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        # Minimal valid 1x1 transparent PNG fallback
        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\x0bIDATx\x9cc`\x00\x02"
            b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        )
    w, h = struct.unpack(">II", png_bytes[16:24])
    bw = 0 if w >= 256 else w
    bh = 0 if h >= 256 else h
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", bw, bh, 0, 0, 1, 32, len(png_bytes), 22)
    return header + entry + png_bytes


def _ensure_android_keystore() -> Path:
    """Return a persistent RSA-2048 signing keystore so generated APKs update cleanly."""
    ks_dir = ws_config.WS_CONTENT_DIR / "apps" / ".keystore"
    ks_dir.mkdir(parents=True, exist_ok=True)
    ks_path = ks_dir / "workshop-release.jks"
    if not ks_path.is_file():
        keytool = shutil.which("keytool") or "/usr/lib/jvm/java-17-openjdk-amd64/bin/keytool"
        subprocess.run(
            [
                keytool,
                "-genkeypair",
                "-keystore",
                str(ks_path),
                "-alias",
                "workshop",
                "-keyalg",
                "RSA",
                "-keysize",
                "2048",
                "-validity",
                "3650",
                "-storepass",
                "workshop_apk_sign",
                "-keypass",
                "workshop_apk_sign",
                "-dname",
                "CN=Workshop Enterprise, O=Workshop CMS, C=US",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return ks_path


def _parse_hex_rgb(accent_color: str) -> tuple[int, int, int]:
    m = re.match(r"^#([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})$", (accent_color or "").strip())
    if not m:
        return (2, 132, 199)
    return int(m.group(1), 16), int(m.group(2), 16), int(m.group(3), 16)


def compile_windows_binaries(
    slug: str,
    app_name: str,
    version: str,
    backend_url: str,
    app_url: str,
    collection: str,
    accent_color: str,
    logo_bytes: bytes,
) -> tuple[bytes, bytes]:
    """Cross-compile a real 64-bit Windows GUI .exe and an NSIS setup installer .exe."""
    mingw_gcc = shutil.which("x86_64-w64-mingw32-gcc-win32") or shutil.which("x86_64-w64-mingw32-gcc")
    windres = shutil.which("x86_64-w64-mingw32-windres")
    makensis = shutil.which("makensis")
    if not mingw_gcc or not windres:
        raise RuntimeError("MinGW-w64 cross-compiler is not available on this host.")

    r, g, b = _parse_hex_rgb(accent_color)
    api_path = (
        f"/ws-json/ws/v2/{collection}"
        if collection in ("posts", "pages")
        else f"/ws-json/app/v1/collections/{collection}"
    )
    endpoint_url = f"{backend_url.rstrip('/')}{api_path}"

    win_c = f"""
#include <windows.h>
#include <winhttp.h>
#include <commctrl.h>
#include <commdlg.h>
#include <shellapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define IDC_BTN_SYNC   101
#define IDC_BTN_PORTAL 102
#define IDC_BTN_EXPORT 103
#define IDC_EDIT_URL   104
#define IDC_EDIT_KEY   105
#define IDC_EDIT_LOG   106

static const wchar_t *APP_TITLE = {_c_wide_str(app_name)};
static const wchar_t *APP_VER   = {_c_wide_str("v" + version + " | Enterprise Suite")};
static const wchar_t *DEF_API   = {_c_wide_str(endpoint_url)};
static const wchar_t *PORTAL_URL = {_c_wide_str(app_url)};

static HWND hEditUrl, hEditKey, hEditLog, hLblStatus;
static HBRUSH hHeaderBrush, hAccentBrush, hBgBrush;
static HFONT hFontTitle, hFontUI, hFontMono;

static void SyncFromBackend(HWND hwnd) {{
    wchar_t urlBuf[1024] = {{0}};
    wchar_t keyBuf[512] = {{0}};
    GetWindowTextW(hEditUrl, urlBuf, 1023);
    GetWindowTextW(hEditKey, keyBuf, 511);

    SetWindowTextW(hLblStatus, L"Connecting to Workshop CMS Backend...");

    URL_COMPONENTS uc;
    ZeroMemory(&uc, sizeof(uc));
    uc.dwStructSize = sizeof(uc);
    wchar_t host[256] = {{0}};
    wchar_t path[768] = {{0}};
    uc.lpszHostName = host;
    uc.dwHostNameLength = 255;
    uc.lpszUrlPath = path;
    uc.dwUrlPathLength = 767;

    if (!WinHttpCrackUrl(urlBuf, 0, 0, &uc)) {{
        SetWindowTextW(hLblStatus, L"Invalid backend URL format.");
        return;
    }}

    HINTERNET hSession = WinHttpOpen(L"WorkshopEnterpriseWin32/1.0", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, NULL, NULL, 0);
    if (!hSession) {{
        SetWindowTextW(hLblStatus, L"WinHTTP session error.");
        return;
    }}

    HINTERNET hConnect = WinHttpConnect(hSession, host, uc.nPort, 0);
    if (!hConnect) {{
        WinHttpCloseHandle(hSession);
        SetWindowTextW(hLblStatus, L"Could not connect to server host.");
        return;
    }}

    DWORD flags = (uc.nScheme == INTERNET_SCHEME_HTTPS) ? WINHTTP_FLAG_SECURE : 0;
    HINTERNET hReq = WinHttpOpenRequest(hConnect, L"GET", path[0] ? path : L"/", NULL, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, flags);
    if (!hReq) {{
        WinHttpCloseHandle(hConnect);
        WinHttpCloseHandle(hSession);
        SetWindowTextW(hLblStatus, L"Failed to open HTTP request.");
        return;
    }}

    if (keyBuf[0] != 0) {{
        wchar_t hdr[600];
        _snwprintf(hdr, 599, L"X-Workshop-Key: %ls\\r\\nAccept: application/json\\r\\n", keyBuf);
        WinHttpAddRequestHeaders(hReq, hdr, (DWORD)-1L, WINHTTP_ADDREQ_FLAG_ADD);
    }} else {{
        WinHttpAddRequestHeaders(hReq, L"Accept: application/json\\r\\n", (DWORD)-1L, WINHTTP_ADDREQ_FLAG_ADD);
    }}

    BOOL ok = WinHttpSendRequest(hReq, WINHTTP_NO_ADDITIONAL_HEADERS, 0, WINHTTP_NO_REQUEST_DATA, 0, 0, 0)
              && WinHttpReceiveResponse(hReq, NULL);

    if (!ok) {{
        SetWindowTextW(hLblStatus, L"Network request failed — verify URL is reachable.");
        WinHttpCloseHandle(hReq);
        WinHttpCloseHandle(hConnect);
        WinHttpCloseHandle(hSession);
        return;
    }}

    DWORD cap = 65536, total = 0, avail = 0;
    char *raw = (char *)malloc(cap);
    if (raw) {{
        while (WinHttpQueryDataAvailable(hReq, &avail) && avail > 0) {{
            if (total + avail + 1 >= cap) {{
                cap *= 2;
                char *tmp = (char *)realloc(raw, cap);
                if (!tmp) break;
                raw = tmp;
            }}
            DWORD readBytes = 0;
            if (!WinHttpReadData(hReq, raw + total, avail, &readBytes) || readBytes == 0) break;
            total += readBytes;
        }}
        raw[total] = 0;

        int wlen = MultiByteToWideChar(CP_UTF8, 0, raw, (int)total, NULL, 0);
        wchar_t *wtext = (wchar_t *)malloc((size_t)(wlen + 64) * sizeof(wchar_t));
        if (wtext) {{
            MultiByteToWideChar(CP_UTF8, 0, raw, (int)total, wtext, wlen);
            wtext[wlen] = 0;
            SetWindowTextW(hEditLog, wtext);
            wchar_t stat[128];
            _snwprintf(stat, 127, L"Synced %lu bytes from Workshop CMS API", (unsigned long)total);
            SetWindowTextW(hLblStatus, stat);
            free(wtext);
        }}
        free(raw);
    }}

    WinHttpCloseHandle(hReq);
    WinHttpCloseHandle(hConnect);
    WinHttpCloseHandle(hSession);
    (void)hwnd;
}}

static void ExportToFile(HWND hwnd) {{
    wchar_t path[MAX_PATH] = L"workshop-export.json";
    OPENFILENAMEW ofn;
    ZeroMemory(&ofn, sizeof(ofn));
    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner = hwnd;
    ofn.lpstrFilter = L"JSON / Text Files (*.json;*.txt)\\0*.json;*.txt\\0All Files (*.*)\\0*.*\\0";
    ofn.lpstrFile = path;
    ofn.nMaxFile = MAX_PATH;
    ofn.Flags = OFN_OVERWRITEPROMPT;
    ofn.lpstrDefExt = L"json";
    if (GetSaveFileNameW(&ofn)) {{
        int len = GetWindowTextLengthW(hEditLog);
        wchar_t *wbuf = (wchar_t *)malloc((size_t)(len + 2) * sizeof(wchar_t));
        if (wbuf) {{
            GetWindowTextW(hEditLog, wbuf, len + 1);
            int ulen = WideCharToMultiByte(CP_UTF8, 0, wbuf, -1, NULL, 0, NULL, NULL);
            char *ubuf = (char *)malloc((size_t)ulen);
            if (ubuf) {{
                WideCharToMultiByte(CP_UTF8, 0, wbuf, -1, ubuf, ulen, NULL, NULL);
                HANDLE hf = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
                if (hf != INVALID_HANDLE_VALUE) {{
                    DWORD written = 0;
                    WriteFile(hf, ubuf, (DWORD)(ulen > 0 ? ulen - 1 : 0), &written, NULL);
                    CloseHandle(hf);
                    SetWindowTextW(hLblStatus, L"Exported live payload to file.");
                }}
                free(ubuf);
            }}
            free(wbuf);
        }}
    }}
}}

LRESULT CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {{
    switch (msg) {{
        case WM_CREATE: {{
            hHeaderBrush = CreateSolidBrush(RGB(15, 23, 42));
            hAccentBrush = CreateSolidBrush(RGB({r}, {g}, {b}));
            hBgBrush     = CreateSolidBrush(RGB(248, 250, 252));
            hFontTitle   = CreateFontW(22, 0, 0, 0, FW_BOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
            hFontUI      = CreateFontW(16, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
            hFontMono    = CreateFontW(15, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, FIXED_PITCH, L"Consolas");

            HWND hT = CreateWindowW(L"STATIC", APP_TITLE, WS_VISIBLE|WS_CHILD, 18, 12, 460, 28, hwnd, NULL, NULL, NULL);
            SendMessageW(hT, WM_SETFONT, (WPARAM)hFontTitle, TRUE);

            HWND hBtnPortal = CreateWindowW(L"BUTTON", L"Open Web Portal", WS_VISIBLE|WS_CHILD|BS_PUSHBUTTON, 640, 12, 150, 32, hwnd, (HMENU)IDC_BTN_PORTAL, NULL, NULL);
            HWND hBtnExport = CreateWindowW(L"BUTTON", L"Export JSON", WS_VISIBLE|WS_CHILD|BS_PUSHBUTTON, 800, 12, 120, 32, hwnd, (HMENU)IDC_BTN_EXPORT, NULL, NULL);

            HWND hLbl1 = CreateWindowW(L"STATIC", L"API Endpoint:", WS_VISIBLE|WS_CHILD, 18, 72, 100, 22, hwnd, NULL, NULL, NULL);
            hEditUrl = CreateWindowW(L"EDIT", DEF_API, WS_VISIBLE|WS_CHILD|WS_BORDER|ES_AUTOHSCROLL, 122, 68, 460, 26, hwnd, (HMENU)IDC_EDIT_URL, NULL, NULL);

            HWND hLbl2 = CreateWindowW(L"STATIC", L"API Key:", WS_VISIBLE|WS_CHILD, 594, 72, 60, 22, hwnd, NULL, NULL, NULL);
            hEditKey = CreateWindowW(L"EDIT", L"", WS_VISIBLE|WS_CHILD|WS_BORDER|ES_PASSWORD|ES_AUTOHSCROLL, 658, 68, 150, 26, hwnd, (HMENU)IDC_EDIT_KEY, NULL, NULL);

            HWND hBtnSync = CreateWindowW(L"BUTTON", L"Sync Live", WS_VISIBLE|WS_CHILD|BS_DEFPUSHBUTTON, 818, 66, 102, 29, hwnd, (HMENU)IDC_BTN_SYNC, NULL, NULL);
            hLblStatus = CreateWindowW(L"STATIC", APP_VER, WS_VISIBLE|WS_CHILD, 18, 104, 902, 20, hwnd, NULL, NULL, NULL);

            hEditLog = CreateWindowW(L"EDIT", L"Syncing initial records from Workshop CMS...", WS_VISIBLE|WS_CHILD|WS_BORDER|ES_MULTILINE|ES_READONLY|WS_VSCROLL|WS_HSCROLL, 18, 130, 902, 405, hwnd, (HMENU)IDC_EDIT_LOG, NULL, NULL);

            HWND ctrls[] = {{hBtnPortal, hBtnExport, hLbl1, hEditUrl, hLbl2, hEditKey, hBtnSync, hLblStatus}};
            for (int i = 0; i < 8; i++) SendMessageW(ctrls[i], WM_SETFONT, (WPARAM)hFontUI, TRUE);
            SendMessageW(hEditLog, WM_SETFONT, (WPARAM)hFontMono, TRUE);

            SyncFromBackend(hwnd);
            break;
        }}
        case WM_PAINT: {{
            PAINTSTRUCT ps;
            HDC hdc = BeginPaint(hwnd, &ps);
            RECT rc;
            GetClientRect(hwnd, &rc);
            RECT hdr = {{0, 0, rc.right, 54}};
            FillRect(hdc, &hdr, hHeaderBrush);
            RECT acc = {{0, 54, rc.right, 58}};
            FillRect(hdc, &acc, hAccentBrush);
            EndPaint(hwnd, &ps);
            return 0;
        }}
        case WM_CTLCOLORSTATIC: {{
            HDC hdc = (HDC)wp;
            HWND ctrl = (HWND)lp;
            RECT rc;
            GetWindowRect(ctrl, &rc);
            POINT pt = {{rc.left, rc.top}};
            ScreenToClient(hwnd, &pt);
            if (pt.y < 54) {{
                SetTextColor(hdc, RGB(248, 250, 252));
                SetBkMode(hdc, TRANSPARENT);
                return (LRESULT)hHeaderBrush;
            }}
            SetTextColor(hdc, RGB(30, 41, 59));
            SetBkMode(hdc, TRANSPARENT);
            return (LRESULT)hBgBrush;
        }}
        case WM_COMMAND:
            if (LOWORD(wp) == IDC_BTN_SYNC) SyncFromBackend(hwnd);
            if (LOWORD(wp) == IDC_BTN_PORTAL) ShellExecuteW(hwnd, L"open", PORTAL_URL, NULL, NULL, SW_SHOWNORMAL);
            if (LOWORD(wp) == IDC_BTN_EXPORT) ExportToFile(hwnd);
            break;
        case WM_DESTROY:
            DeleteObject(hHeaderBrush);
            DeleteObject(hAccentBrush);
            DeleteObject(hBgBrush);
            DeleteObject(hFontTitle);
            DeleteObject(hFontUI);
            DeleteObject(hFontMono);
            PostQuitMessage(0);
            break;
        default:
            return DefWindowProcW(hwnd, msg, wp, lp);
    }}
    return 0;
}}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, LPWSTR lpCmd, int nShow) {{
    (void)hPrev; (void)lpCmd; (void)nShow;
    INITCOMMONCONTROLSEX icc = {{ sizeof(icc), ICC_STANDARD_CLASSES }};
    InitCommonControlsEx(&icc);
    WNDCLASSW wc = {{0}};
    wc.lpfnWndProc = WndProc;
    wc.hInstance = hInst;
    wc.hIcon = LoadIconW(hInst, MAKEINTRESOURCEW(1));
    wc.hCursor = LoadCursorW(NULL, IDC_ARROW);
    wc.hbrBackground = CreateSolidBrush(RGB(248, 250, 252));
    wc.lpszClassName = L"WorkshopWinEnterprise";
    RegisterClassW(&wc);
    HWND hwnd = CreateWindowW(
        L"WorkshopWinEnterprise", APP_TITLE,
        WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_VISIBLE,
        CW_USEDEFAULT, CW_USEDEFAULT, 954, 592,
        NULL, NULL, hInst, NULL
    );
    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0)) {{
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }}
    return (int)msg.wParam;
}}
"""

    ico_bytes = _png_to_ico(logo_bytes)
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        (td_p / "app.ico").write_bytes(ico_bytes)
        (td_p / "res.rc").write_text('1 ICON "app.ico"\n', encoding="utf-8")
        (td_p / "app.c").write_text(win_c, encoding="utf-8")

        subprocess.run([windres, "res.rc", "-O", "coff", "-o", "res.o"], cwd=td, check=True)
        exe_name = f"{slug}.exe"
        subprocess.run(
            [
                mingw_gcc,
                "-O2",
                "-mwindows",
                "-municode",
                "app.c",
                "res.o",
                "-o",
                exe_name,
                "-lwinhttp",
                "-lcomctl32",
                "-lshell32",
                "-lcomdlg32",
                "-lgdi32",
                "-static-libgcc",
            ],
            cwd=td,
            check=True,
        )
        exe_bytes = (td_p / exe_name).read_bytes()

        setup_bytes = b""
        if makensis:
            safe_name = _nsis_str(app_name)
            setup_name = f"{slug}-setup-win64.exe"
            (td_p / "setup.nsi").write_text(
                f"""Unicode True
Name "{safe_name}"
OutFile "{setup_name}"
InstallDir "$LOCALAPPDATA\\{safe_name}"
RequestExecutionLevel user
Icon "app.ico"
Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Section "Install"
  SetOutPath "$INSTDIR"
  File "{exe_name}"
  WriteUninstaller "$INSTDIR\\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\\{safe_name}"
  CreateShortcut "$SMPROGRAMS\\{safe_name}\\{safe_name}.lnk" "$INSTDIR\\{exe_name}"
  CreateShortcut "$SMPROGRAMS\\{safe_name}\\Uninstall.lnk" "$INSTDIR\\Uninstall.exe"
  CreateShortcut "$DESKTOP\\{safe_name}.lnk" "$INSTDIR\\{exe_name}"
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\\{safe_name}.lnk"
  Delete "$SMPROGRAMS\\{safe_name}\\{safe_name}.lnk"
  Delete "$SMPROGRAMS\\{safe_name}\\Uninstall.lnk"
  RMDir "$SMPROGRAMS\\{safe_name}"
  Delete "$INSTDIR\\{exe_name}"
  Delete "$INSTDIR\\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
""",
                encoding="utf-8",
            )
            subprocess.run([makensis, "-V1", "setup.nsi"], cwd=td, check=True)
            setup_bytes = (td_p / setup_name).read_bytes()

        return exe_bytes, setup_bytes


def compile_android_apk(
    slug: str,
    app_name: str,
    bundle_id: str,
    version: str,
    backend_url: str,
    app_url: str,
    collection: str,
    accent_color: str,
    logo_bytes: bytes,
) -> bytes:
    """Compile, dex, zipalign, and sign a real installable Android .apk package."""
    aapt = shutil.which("aapt")
    javac = shutil.which("javac") or "/usr/lib/jvm/java-17-openjdk-amd64/bin/javac"
    dalvik = shutil.which("dalvik-exchange")
    zipalign = shutil.which("zipalign")
    apksigner = shutil.which("apksigner")
    if not (aapt and dalvik and zipalign and apksigner and os.path.isfile(ANDROID_JAR_PATH)):
        raise RuntimeError("Android APK build toolchain is not available on this host.")

    pkg_parts = bundle_id.split(".")
    pkg_rel = "/".join(pkg_parts)
    api_path = (
        f"/ws-json/ws/v2/{collection}"
        if collection in ("posts", "pages")
        else f"/ws-json/app/v1/collections/{collection}"
    )
    api_endpoint = f"{backend_url.rstrip('/')}{api_path}"
    ks_path = _ensure_android_keystore()

    main_java = f"""package {bundle_id};

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;

public class MainActivity extends Activity {{
    private static final String APP_NAME = {_java_str(app_name)};
    private static final String PORTAL_URL = {_java_str(app_url)};
    private static final String API_URL = {_java_str(api_endpoint)};
    private static final String ACCENT_HEX = {_java_str(accent_color)};

    private WebView webView;
    private LinearLayout dataPanel;
    private ListView listView;
    private TextView statusText;
    private EditText keyInput;
    private final ArrayList<String> rows = new ArrayList<String>();
    private ArrayAdapter<String> adapter;

    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);
        int accent = Color.parseColor(ACCENT_HEX);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.parseColor("#F8FAFC"));

        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setBackgroundColor(Color.parseColor("#0F172A"));
        header.setPadding(28, 24, 28, 24);
        header.setGravity(Gravity.CENTER_VERTICAL);

        TextView title = new TextView(this);
        title.setText(APP_NAME);
        title.setTextColor(Color.WHITE);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout.LayoutParams tLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        header.addView(title, tLp);

        Button btnPortal = new Button(this);
        btnPortal.setText("Portal");
        btnPortal.setTextColor(Color.WHITE);
        btnPortal.setBackgroundColor(accent);
        header.addView(btnPortal);

        Button btnData = new Button(this);
        btnData.setText("Live Data");
        btnData.setTextColor(Color.WHITE);
        btnData.setBackgroundColor(Color.parseColor("#334155"));
        header.addView(btnData);

        root.addView(header);

        View bar = new View(this);
        bar.setBackgroundColor(accent);
        root.addView(bar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 6));

        webView = new WebView(this);
        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setLoadWithOverviewMode(true);
        ws.setUseWideViewPort(true);
        webView.setWebViewClient(new WebViewClient());
        webView.loadUrl(PORTAL_URL);
        root.addView(webView, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        dataPanel = new LinearLayout(this);
        dataPanel.setOrientation(LinearLayout.VERTICAL);
        dataPanel.setPadding(24, 20, 24, 20);
        dataPanel.setVisibility(View.GONE);

        LinearLayout keyRow = new LinearLayout(this);
        keyRow.setOrientation(LinearLayout.HORIZONTAL);
        keyInput = new EditText(this);
        keyInput.setHint("X-Workshop-Key (optional)");
        keyRow.addView(keyInput, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button btnSync = new Button(this);
        btnSync.setText("Sync");
        btnSync.setTextColor(Color.WHITE);
        btnSync.setBackgroundColor(accent);
        keyRow.addView(btnSync);
        dataPanel.addView(keyRow);

        statusText = new TextView(this);
        statusText.setText("Ready");
        statusText.setPadding(4, 12, 4, 12);
        dataPanel.addView(statusText);

        listView = new ListView(this);
        adapter = new ArrayAdapter<String>(this, android.R.layout.simple_list_item_1, rows);
        listView.setAdapter(adapter);
        dataPanel.addView(listView, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        root.addView(dataPanel, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        setContentView(root);

        btnPortal.setOnClickListener(new View.OnClickListener() {{
            @Override public void onClick(View v) {{
                dataPanel.setVisibility(View.GONE);
                webView.setVisibility(View.VISIBLE);
                webView.reload();
            }}
        }});

        btnData.setOnClickListener(new View.OnClickListener() {{
            @Override public void onClick(View v) {{
                webView.setVisibility(View.GONE);
                dataPanel.setVisibility(View.VISIBLE);
                fetchRecords();
            }}
        }});

        btnSync.setOnClickListener(new View.OnClickListener() {{
            @Override public void onClick(View v) {{ fetchRecords(); }}
        }});
    }}

    private void fetchRecords() {{
        final String apiKey = keyInput.getText().toString().trim();
        statusText.setText("Syncing " + API_URL + " ...");
        final Handler ui = new Handler(Looper.getMainLooper());
        new Thread(new Runnable() {{
            @Override public void run() {{
                try {{
                    HttpURLConnection conn = (HttpURLConnection) new URL(API_URL).openConnection();
                    conn.setRequestMethod("GET");
                    conn.setRequestProperty("Accept", "application/json");
                    if (!apiKey.isEmpty()) conn.setRequestProperty("X-Workshop-Key", apiKey);
                    conn.setConnectTimeout(8000);
                    conn.setReadTimeout(8000);
                    BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream()));
                    StringBuilder sb = new StringBuilder();
                    String line;
                    while ((line = br.readLine()) != null) sb.append(line);
                    br.close();
                    JSONObject obj = new JSONObject(sb.toString());
                    JSONArray arr = obj.optJSONArray("items");
                    final ArrayList<String> loaded = new ArrayList<String>();
                    if (arr != null) {{
                        for (int i = 0; i < arr.length(); i++) {{
                            JSONObject item = arr.getJSONObject(i);
                            String title = "#" + item.optInt("id");
                            JSONObject tObj = item.optJSONObject("title");
                            JSONObject dObj = item.optJSONObject("data");
                            if (tObj != null) title += " — " + tObj.optString("rendered");
                            else if (dObj != null) title += " — " + dObj.toString();
                            loaded.add(title);
                        }}
                    }}
                    ui.post(new Runnable() {{
                        @Override public void run() {{
                            rows.clear();
                            rows.addAll(loaded);
                            adapter.notifyDataSetChanged();
                            statusText.setText("Synced " + loaded.size() + " record(s)");
                        }}
                    }});
                }} catch (final Exception ex) {{
                    ui.post(new Runnable() {{
                        @Override public void run() {{ statusText.setText("Error: " + ex.getMessage()); }}
                    }});
                }}
            }}
        }}).start();
    }}

    @Override
    public void onBackPressed() {{
        if (webView != null && webView.getVisibility() == View.VISIBLE && webView.canGoBack()) {{
            webView.goBack();
        }} else {{
            super.onBackPressed();
        }}
    }}
}}
"""

    with tempfile.TemporaryDirectory() as atd:
        ap = Path(atd)
        src_dir = ap / "src" / pkg_rel
        src_dir.mkdir(parents=True)
        (ap / "res" / "drawable").mkdir(parents=True)
        (ap / "res" / "values").mkdir(parents=True)
        (ap / "gen").mkdir()
        (ap / "obj").mkdir()

        if logo_bytes:
            (ap / "res" / "drawable" / "ic_launcher.png").write_bytes(logo_bytes)
        else:
            # 1x1 PNG fallback
            (ap / "res" / "drawable" / "ic_launcher.png").write_bytes(_png_to_ico(b"")[22:])

        (ap / "res" / "values" / "strings.xml").write_text(
            f'<?xml version="1.0" encoding="utf-8"?><resources><string name="app_name">{xml_escape(app_name)}</string></resources>\n',
            encoding="utf-8",
        )
        (ap / "AndroidManifest.xml").write_text(
            f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{xml_escape(bundle_id)}"
    android:versionCode="1"
    android:versionName="{xml_escape(version)}">
    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="33" />
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <application
        android:label="@string/app_name"
        android:icon="@drawable/ic_launcher"
        android:usesCleartextTraffic="true">
        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:theme="@android:style/Theme.Material.Light.NoActionBar">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
""",
            encoding="utf-8",
        )
        (src_dir / "MainActivity.java").write_text(main_java, encoding="utf-8")

        subprocess.run(
            [aapt, "package", "-f", "-m", "-J", "gen", "-M", "AndroidManifest.xml", "-S", "res", "-I", ANDROID_JAR_PATH],
            cwd=atd,
            check=True,
        )
        subprocess.run(
            [
                javac,
                "-source",
                "1.8",
                "-target",
                "1.8",
                "-classpath",
                ANDROID_JAR_PATH,
                "-d",
                "obj",
                f"gen/{pkg_rel}/R.java",
                f"src/{pkg_rel}/MainActivity.java",
            ],
            cwd=atd,
            check=True,
        )
        subprocess.run([dalvik, "--dex", "--output=classes.dex", "obj"], cwd=atd, check=True)
        subprocess.run(
            [aapt, "package", "-f", "-M", "AndroidManifest.xml", "-S", "res", "-I", ANDROID_JAR_PATH, "-F", "app.unaligned.apk"],
            cwd=atd,
            check=True,
        )
        subprocess.run([aapt, "add", "app.unaligned.apk", "classes.dex"], cwd=atd, check=True)
        subprocess.run([zipalign, "-p", "-f", "4", "app.unaligned.apk", "app.aligned.apk"], cwd=atd, check=True)
        out_apk = ap / f"{slug}-release.apk"
        subprocess.run(
            [
                apksigner,
                "sign",
                "--ks",
                str(ks_path),
                "--ks-pass",
                "pass:workshop_apk_sign",
                "--key-pass",
                "pass:workshop_apk_sign",
                "--out",
                str(out_apk),
                "app.aligned.apk",
            ],
            cwd=atd,
            check=True,
        )
        return out_apk.read_bytes()


def compile_linux_binaries(
    slug: str,
    app_name: str,
    version: str,
    backend_url: str,
    app_url: str,
    collection: str,
    py_client: str,
    cfg_json: str,
    logo_bytes: bytes,
) -> tuple[bytes, bytes]:
    """Compile a native 64-bit Linux ELF binary and a real installable .deb package."""
    gcc = shutil.which("gcc")
    dpkg_deb = shutil.which("dpkg-deb")
    if not gcc:
        raise RuntimeError("GCC is not available on this host.")

    linux_c = f"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static const char *APP_NAME = {_c_utf8_str(app_name)};
static const char *APP_VER  = {_c_utf8_str(version)};
static const char *PORTAL   = {_c_utf8_str(app_url)};
static const char *BACKEND  = {_c_utf8_str(backend_url)};
static const char *COL      = {_c_utf8_str(collection)};
static const char *SLUG     = {_c_utf8_str(slug)};

int main(int argc, char **argv) {{
    if (argc > 1 && strcmp(argv[1], "--version") == 0) {{
        printf("%s v%s (Workshop CMS Enterprise)\\n", APP_NAME, APP_VER);
        return 0;
    }}
    if (argc > 1 && strcmp(argv[1], "--sync") == 0) {{
        char url[1024];
        if (strcmp(COL, "posts") == 0 || strcmp(COL, "pages") == 0)
            snprintf(url, sizeof(url), "%s/ws-json/ws/v2/%s", BACKEND, COL);
        else
            snprintf(url, sizeof(url), "%s/ws-json/app/v1/collections/%s", BACKEND, COL);
        execlp("curl", "curl", "-fsSL", url, NULL);
        return 1;
    }}
    char gui_py[512];
    snprintf(gui_py, sizeof(gui_py), "/usr/share/%s/app.py", SLUG);
    if (access(gui_py, R_OK) == 0 && (getenv("DISPLAY") || getenv("WAYLAND_DISPLAY"))) {{
        execlp("python3", "python3", gui_py, NULL);
    }}
    if (getenv("DISPLAY") || getenv("WAYLAND_DISPLAY")) {{
        execlp("xdg-open", "xdg-open", PORTAL, NULL);
    }}
    printf("=== %s v%s ===\\nBackend: %s\\nPortal:  %s\\nRun with --sync to fetch live JSON or open %s in your browser.\\n",
           APP_NAME, APP_VER, BACKEND, PORTAL, PORTAL);
    return 0;
}}
"""

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        (td_p / "linux_main.c").write_text(linux_c, encoding="utf-8")
        bin_path = td_p / slug
        subprocess.run([gcc, "-O2", "linux_main.c", "-o", str(bin_path)], cwd=td, check=True)
        elf_bytes = bin_path.read_bytes()

        deb_bytes = b""
        if dpkg_deb:
            pkg = td_p / "pkg"
            (pkg / "DEBIAN").mkdir(parents=True)
            (pkg / "usr" / "local" / "bin").mkdir(parents=True)
            (pkg / "usr" / "share" / "applications").mkdir(parents=True)
            (pkg / "usr" / "share" / "pixmaps").mkdir(parents=True)
            (pkg / "usr" / "share" / slug).mkdir(parents=True)

            target_bin = pkg / "usr" / "local" / "bin" / slug
            target_bin.write_bytes(elf_bytes)
            os.chmod(target_bin, 0o755)

            (pkg / "usr" / "share" / slug / "app.py").write_text(py_client, encoding="utf-8")
            (pkg / "usr" / "share" / slug / "config.json").write_text(cfg_json, encoding="utf-8")
            if logo_bytes:
                (pkg / "usr" / "share" / "pixmaps" / f"{slug}.png").write_bytes(logo_bytes)

            (pkg / "usr" / "share" / "applications" / f"{slug}.desktop").write_text(
                f"[Desktop Entry]\nType=Application\nName={app_name}\nExec=/usr/local/bin/{slug}\nIcon={slug}\nTerminal=false\nCategories=Utility;Office;\n",
                encoding="utf-8",
            )
            (pkg / "DEBIAN" / "control").write_text(
                f"Package: {slug}\n"
                f"Version: {version}\n"
                "Section: utils\n"
                "Priority: optional\n"
                "Architecture: amd64\n"
                "Maintainer: Workshop Enterprise <admin@workshop-cms.org>\n"
                f"Description: {app_name} Linux Desktop Client backed by Workshop CMS\n",
                encoding="utf-8",
            )
            deb_path = td_p / f"{slug}_{version}_amd64.deb"
            subprocess.run([dpkg_deb, "--build", str(pkg), str(deb_path)], cwd=td, check=True)
            deb_bytes = deb_path.read_bytes()

        return elf_bytes, deb_bytes


def compile_macos_dmg(
    slug: str,
    app_name: str,
    bundle_id: str,
    version: str,
    py_client: str,
    cfg_json: str,
    app_url: str,
    logo_bytes: bytes,
) -> bytes:
    """Create a real mountable macOS .dmg disk image containing the .app bundle."""
    geniso = shutil.which("genisoimage")
    if not geniso:
        return b""

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        stage = td_p / "stage"
        contents = stage / f"{app_name}.app" / "Contents"
        (contents / "MacOS").mkdir(parents=True)
        (contents / "Resources").mkdir(parents=True)

        (contents / "Info.plist").write_text(
            f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>{xml_escape(app_name)}</string>
  <key>CFBundleDisplayName</key><string>{xml_escape(app_name)}</string>
  <key>CFBundleIdentifier</key><string>{xml_escape(bundle_id)}</string>
  <key>CFBundleVersion</key><string>{xml_escape(version)}</string>
  <key>CFBundleShortVersionString</key><string>{xml_escape(version)}</string>
  <key>CFBundleExecutable</key><string>launch</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
""",
            encoding="utf-8",
        )
        launch_sh = contents / "MacOS" / "launch"
        launch_sh.write_text(
            f"#!/bin/bash\nDIR=\"$(cd \"$(dirname \"$0\")/../Resources\" && pwd)\"\n"
            f"if command -v python3 >/dev/null 2>&1 && python3 -c \"import tkinter\" >/dev/null 2>&1; then\n"
            f"  exec python3 \"$DIR/app.py\"\n"
            f"else\n"
            f"  exec open {json.dumps(app_url)}\n"
            f"fi\n",
            encoding="utf-8",
        )
        os.chmod(launch_sh, 0o755)
        (contents / "Resources" / "app.py").write_text(py_client, encoding="utf-8")
        (contents / "Resources" / "config.json").write_text(cfg_json, encoding="utf-8")
        if logo_bytes:
            (contents / "Resources" / "icon.png").write_bytes(logo_bytes)

        dmg_path = td_p / f"{slug}-{version}-macOS.dmg"
        subprocess.run(
            [geniso, "-V", app_name[:32], "-R", "-J", "-quiet", "-o", str(dmg_path), str(stage)],
            cwd=td,
            check=True,
        )
        return dmg_path.read_bytes()
