#!/usr/bin/env python3
"""
Workshop CMS Command-Line Utility (`manage.py`).
Usage:
  python3 manage.py runserver 0.0.0.0:3000
  python3 manage.py migrate
  python3 manage.py check
"""

import sys
import tempfile
import traceback
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from workshop.server import boot_workshop, run_server


def _parse_addr(args: list[str]) -> tuple[str, int]:
    host = "0.0.0.0"
    port = 3000
    for idx, arg in enumerate(args):
        if arg.startswith("--port="):
            port = int(arg.split("=", 1)[1])
        elif arg == "--port" and idx + 1 < len(args):
            port = int(args[idx + 1])
        elif arg.startswith("--host="):
            host = arg.split("=", 1)[1]
        elif arg == "--host" and idx + 1 < len(args):
            host = args[idx + 1]
        elif ":" in arg and not arg.startswith("-"):
            h, p = arg.rsplit(":", 1)
            if p.isdigit():
                host = h or "0.0.0.0"
                port = int(p)
        elif arg.isdigit():
            port = int(arg)
    return host, port


def main() -> None:
    boot_log = Path(tempfile.gettempdir()) / "workshop-boot.log"
    try:
        boot_log.write_text(f"argv={sys.argv}\nroot={ROOT_DIR}\n", encoding="utf-8")
    except Exception:
        pass

    args = sys.argv[1:]
    cmd = args[0] if args else "runserver"

    if cmd == "runserver":
        host, port = _parse_addr(args[1:])
        try:
            run_server(host, port)
        except Exception:
            try:
                with open(boot_log, "a", encoding="utf-8") as f:
                    traceback.print_exc(file=f)
            except Exception:
                pass
            raise
    elif cmd == "migrate":
        boot_workshop()
        print("Workshop CMS database schema migrated and seeded.")
    elif cmd == "check":
        boot_workshop()
        print("System check identified no issues (0 silenced).")
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
