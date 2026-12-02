#!/usr/bin/env python3
"""
Workshop CMS — Cross-Platform Desktop App & Self-Hosting Controller (`Desktop/workshop_desktop.py`).

Runs on Windows, macOS, and Linux:
- Automatically prepares persistent storage on the local hard drive
- Starts Workshop CMS on localhost (default port 3000)
- Optionally connects `Tunnel/tunnel_manager.py` to publish worldwide over Wi-Fi
- Opens the native Desktop Control Window (Tkinter if GUI available, or CLI + browser)
"""

from __future__ import annotations

import argparse
import ctypes
import os
import platform
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import IO, Any

DESKTOP_DIR = Path(__file__).resolve().parent
ROOT_DIR = DESKTOP_DIR.parent
TUNNEL_SCRIPT = (ROOT_DIR / "Tunnel" / "tunnel_manager.py").resolve()
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def default_data_dir() -> Path:
    sys_name = platform.system()
    if sys_name == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return (base / "WorkshopCMS").resolve()
    if sys_name == "Darwin":
        return (Path.home() / "Library" / "Application Support" / "WorkshopCMS").resolve()
    return (Path.home() / ".local" / "share" / "workshop-cms").resolve()


def validate_port(port: int) -> int:
    if not (1024 <= int(port) <= 65535):
        raise ValueError(f"Port must be between 1024 and 65535 (got {port}).")
    return int(port)


def prepare_workspace(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "public_html").mkdir(exist_ok=True)
    (data_dir / "ws-content").mkdir(exist_ok=True)
    (data_dir / "logs").mkdir(exist_ok=True)


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def _probe_workshop_http(url: str, timeout_s: float = 1.5) -> bool:
    try:
        req = urllib.request.Request(url, method="HEAD")
        with _DIRECT_OPENER.open(req, timeout=timeout_s) as resp:
            return resp.status < 500
    except urllib.request.HTTPError as err:
        return err.code < 500
    except Exception:
        return False


def wait_for_server(url: str, timeout_s: float = 15.0, proc: subprocess.Popen[Any] | None = None) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            return False
        if _probe_workshop_http(url, timeout_s=1.5):
            return True
        time.sleep(0.25)
    return False


def _show_error(title: str, message: str) -> None:
    if sys.stderr is not None:
        try:
            print(f"[{title}] {message}", file=sys.stderr, flush=True)
        except Exception:
            pass
    if os.name == "nt":
        try:
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
        except Exception:
            pass


def _find_python_exe() -> str:
    # Prefer console python.exe for background server subprocess if running under pythonw.exe
    exe = Path(sys.executable)
    if os.name == "nt" and exe.name.lower() == "pythonw.exe":
        alt = exe.with_name("python.exe")
        if alt.is_file():
            return str(alt)
    return sys.executable


class WorkshopDesktopController:
    def __init__(self, port: int = 3000, provider: str = "cloudflare", data_dir: Path | None = None) -> None:
        self.port = validate_port(port)
        self.provider = provider
        self.data_dir = (data_dir or default_data_dir()).resolve()
        self.log_dir = self.data_dir / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.server_log_path = self.log_dir / "workshop-server.log"
        self.tunnel_log_path = self.log_dir / "workshop-tunnel.log"
        self.server_proc: subprocess.Popen[Any] | None = None
        self.tunnel_proc: subprocess.Popen[Any] | None = None
        self._server_log_fh: IO[bytes] | None = None
        self._tunnel_log_fh: IO[bytes] | None = None
        self.owns_server: bool = False
        self._update_urls()

    def _update_urls(self) -> None:
        self.local_url = f"http://127.0.0.1:{self.port}/"
        self.admin_url = f"http://127.0.0.1:{self.port}/ws-admin/"

    def start_server(self) -> bool:
        if self.server_proc and self.server_proc.poll() is None:
            return True

        # Check if Workshop CMS is already serving on requested port
        if _probe_workshop_http(self.local_url, timeout_s=0.8):
            self.owns_server = False
            return True

        # If a non-HTTP service occupies the default port, automatically select next free port
        if _is_port_open("127.0.0.1", self.port):
            for cand in range(self.port + 1, min(65535, self.port + 25)):
                if not _is_port_open("127.0.0.1", cand):
                    self.port = cand
                    self._update_urls()
                    break

        manage_py = (ROOT_DIR / "manage.py").resolve()
        if not manage_py.is_file():
            raise FileNotFoundError(f"Could not find manage.py at {manage_py}")

        cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        if self._server_log_fh is not None:
            try:
                self._server_log_fh.close()
            except Exception:
                pass
        self._server_log_fh = open(self.server_log_path, "wb")

        py_exe = _find_python_exe()
        self.server_proc = subprocess.Popen(
            [py_exe, str(manage_py), "runserver", f"127.0.0.1:{self.port}"],
            cwd=str(ROOT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=self._server_log_fh,
            stderr=subprocess.STDOUT,
            creationflags=cflags,
        )
        self.owns_server = True
        ready = wait_for_server(self.local_url, timeout_s=15.0, proc=self.server_proc)
        return ready

    def read_server_log_tail(self, max_bytes: int = 1200) -> str:
        try:
            raw = self.server_log_path.read_bytes()
            return raw[-max_bytes:].decode("utf-8", errors="replace").strip()
        except Exception:
            return ""

    def start_tunnel(self) -> bool:
        if not TUNNEL_SCRIPT.is_file():
            return False
        if self.tunnel_proc and self.tunnel_proc.poll() is None:
            return True
        cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        if self._tunnel_log_fh is not None:
            try:
                self._tunnel_log_fh.close()
            except Exception:
                pass
        self._tunnel_log_fh = open(self.tunnel_log_path, "wb")
        self.tunnel_proc = subprocess.Popen(
            [_find_python_exe(), str(TUNNEL_SCRIPT), "--provider", self.provider, "--port", str(self.port)],
            cwd=str(ROOT_DIR / "Tunnel"),
            stdin=subprocess.DEVNULL,
            stdout=self._tunnel_log_fh,
            stderr=subprocess.STDOUT,
            creationflags=cflags,
        )
        return True

    def stop_tunnel(self) -> None:
        if self.tunnel_proc and self.tunnel_proc.poll() is None:
            self.tunnel_proc.terminate()
            try:
                self.tunnel_proc.wait(timeout=4)
            except Exception:
                self.tunnel_proc.kill()
        self.tunnel_proc = None
        if self._tunnel_log_fh is not None:
            try:
                self._tunnel_log_fh.close()
            except Exception:
                pass
            self._tunnel_log_fh = None

    def stop_all(self) -> None:
        self.stop_tunnel()
        if self.server_proc and self.server_proc.poll() is None:
            self.server_proc.terminate()
            try:
                self.server_proc.wait(timeout=4)
            except Exception:
                self.server_proc.kill()
        self.server_proc = None
        if self._server_log_fh is not None:
            try:
                self._server_log_fh.close()
            except Exception:
                pass
            self._server_log_fh = None


def run_gui_or_cli(ctrl: WorkshopDesktopController, open_browser: bool, worldwide: bool) -> int:
    ready = ctrl.start_server()
    if not ready:
        tail = ctrl.read_server_log_tail()
        ctrl.stop_all()
        detail = f"\n\nDetails ({ctrl.server_log_path}):\n{tail}" if tail else f"\n\nCheck log: {ctrl.server_log_path}"
        _show_error("Workshop CMS — Server Startup Failed", f"Workshop CMS local server could not start on port {ctrl.port}.{detail}")
        return 1

    if worldwide:
        ctrl.start_tunnel()

    has_display = (
        platform.system() in ("Windows", "Darwin")
        or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    )

    if has_display:
        try:
            import tkinter as tk
            from tkinter import messagebox

            root = tk.Tk()
            root.title("Workshop CMS — Desktop Control Center")
            root.geometry("540x360")
            root.configure(bg="#0f172a")

            tk.Label(
                root,
                text="Workshop CMS Desktop",
                font=("Segoe UI", 18, "bold"),
                fg="#f8fafc",
                bg="#0f172a",
            ).pack(pady=(22, 4))
            tk.Label(
                root,
                text=f"Running locally on {ctrl.local_url}",
                font=("Consolas", 11),
                fg="#38bdf8",
                bg="#0f172a",
            ).pack(pady=(0, 18))

            btn_frame = tk.Frame(root, bg="#0f172a")
            btn_frame.pack(pady=8)

            tk.Button(
                btn_frame,
                text="Open Website",
                width=18,
                bg="#0284c7",
                fg="#ffffff",
                command=lambda: webbrowser.open(ctrl.local_url),
            ).grid(row=0, column=0, padx=8, pady=6)

            tk.Button(
                btn_frame,
                text="Open Admin Dashboard",
                width=20,
                bg="#b45309",
                fg="#ffffff",
                command=lambda: webbrowser.open(ctrl.admin_url),
            ).grid(row=0, column=1, padx=8, pady=6)

            status_var = tk.StringVar(
                value="Worldwide Tunnel: ACTIVE" if worldwide else "Worldwide Tunnel: Offline (Local Only)"
            )
            tk.Label(
                root,
                textvariable=status_var,
                font=("Segoe UI", 10, "bold"),
                fg="#34d399" if worldwide else "#fbbf24",
                bg="#0f172a",
            ).pack(pady=12)

            def _toggle_tunnel() -> None:
                if ctrl.tunnel_proc and ctrl.tunnel_proc.poll() is None:
                    ctrl.stop_tunnel()
                    status_var.set("Worldwide Tunnel: Offline (Local Only)")
                else:
                    if ctrl.start_tunnel():
                        status_var.set(f"Worldwide Tunnel: Starting ({ctrl.provider})...")
                    else:
                        messagebox.showwarning("Tunnel", "Tunnel manager or binary is not configured.")

            tk.Button(
                root,
                text="Start / Stop Worldwide Tunnel",
                width=28,
                bg="#10b981",
                fg="#0f172a",
                command=_toggle_tunnel,
            ).pack(pady=6)

            if open_browser:
                threading.Timer(0.3, lambda: webbrowser.open(ctrl.admin_url)).start()

            def _on_close() -> None:
                ctrl.stop_all()
                root.destroy()

            root.protocol("WM_DELETE_WINDOW", _on_close)
            root.mainloop()
            return 0
        except Exception:
            pass

    # Headless / Embedded runtime fallback (server is confirmed live before opening browser)
    if sys.stdout is not None:
        try:
            print(f"[Workshop Desktop] Server live at: {ctrl.local_url}", flush=True)
            print(f"[Workshop Desktop] Admin dashboard: {ctrl.admin_url}", flush=True)
        except Exception:
            pass
    if open_browser and has_display:
        webbrowser.open(ctrl.admin_url)

    # If reusing an already-active Workshop server and no GUI window was opened, exit cleanly.
    if not ctrl.owns_server and not ctrl.tunnel_proc:
        return 0

    stop_ev = threading.Event()

    def _sig_handler(_s: int, _f: Any) -> None:
        stop_ev.set()

    signal.signal(signal.SIGINT, _sig_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _sig_handler)

    try:
        while not stop_ev.is_set():
            if ctrl.server_proc and ctrl.server_proc.poll() is not None:
                break
            stop_ev.wait(0.5)
    finally:
        ctrl.stop_all()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Workshop CMS Cross-Platform Desktop Launcher")
    parser.add_argument("--port", type=int, default=3000, help="Local port (default 3000)")
    parser.add_argument("--data-dir", default=None, help="Persistent data directory on hard disk")
    parser.add_argument("--worldwide", action="store_true", help="Also start Worldwide Publishing Tunnel")
    parser.add_argument("--provider", default="cloudflare", choices=("cloudflare", "ngrok", "ssh_reverse"))
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    parser.add_argument("--check", action="store_true", help="Verify desktop environment and exit")
    args = parser.parse_args()

    data_path = Path(args.data_dir).resolve() if args.data_dir else default_data_dir()
    prepare_workspace(data_path)

    if args.check:
        print(f"OS={platform.system()} Arch={platform.machine()} DataDir={data_path} Port={validate_port(args.port)}")
        return 0

    ctrl = WorkshopDesktopController(port=args.port, provider=args.provider, data_dir=data_path)
    return run_gui_or_cli(ctrl, open_browser=not args.no_browser, worldwide=args.worldwide)


if __name__ == "__main__":
    raise SystemExit(main())
