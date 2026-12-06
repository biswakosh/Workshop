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
    elif cmd in ("migrate", "initdb"):
        boot_workshop()
        print("Workshop CMS database schema migrated and initialized.")
    elif cmd == "testdb":
        import ws_config
        from ws_includes.db_dialects import test_database_connection
        cfg = ws_config.get_db_config(mask_password=False)
        ok, msg = test_database_connection(cfg)
        print(msg)
        if not ok:
            sys.exit(1)
    elif cmd == "createsuperuser":
        import getpass
        import ws_config
        from ws_includes.auth import hash_password, validate_strong_password
        from ws_includes.db import wsdb
        from ws_includes.formatting import now_iso

        boot_workshop()
        uname = input("Username (admin): ").strip() or "admin"
        email = input("Email (admin@example.com): ").strip() or "admin@example.com"
        pwd = getpass.getpass("Strong Password: ")
        ok_pw, pw_msg = validate_strong_password(pwd, uname)
        if not ok_pw:
            print(f"Error: {pw_msg}")
            sys.exit(1)
        p = ws_config.WS_TABLE_PREFIX
        existing = wsdb.get_row(f"SELECT ID FROM {p}users WHERE LOWER(user_login) = LOWER(?)", (uname,))
        if existing:
            wsdb.execute(
                f"UPDATE {p}users SET user_pass = ?, user_email = ?, user_role = 'administrator' WHERE ID = ?",
                (hash_password(pwd), email, existing["ID"]),
            )
            print(f"Updated administrator password for '{uname}'.")
        else:
            wsdb.execute(
                f"INSERT INTO {p}users (user_login, user_pass, user_nicename, user_email, user_registered, display_name, user_role) VALUES (?, ?, ?, ?, ?, ?, 'administrator')",
                (uname, hash_password(pwd), uname.lower(), email, now_iso(), uname),
            )
            print(f"Created administrator '{uname}'.")
    elif cmd == "check":
        boot_workshop()
        print("System check identified no issues (0 silenced).")
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
