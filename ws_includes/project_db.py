"""
Workshop Per-Project Database Manager (`ws_includes/project_db.py`).

Enables creating, wiring, browsing, querying, modifying, and exporting isolated
databases for BOTH Studio applications (`ws-content/apps/<folder>/`) and
Public html projects (`public_html/<folder>/`).
"""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from typing import Any

import ws_config
from ws_includes.db_dialects import test_database_connection

ALLOWED_DB_EXTENSIONS = (".db", ".sqlite", ".sqlite3")
SKIP_SCAN_DIRS = {"node_modules", ".venv", ".pylibs", ".git", "__pycache__", "vendor", "dist", "build"}
ALLOWED_SQL_TYPES = {
    "TEXT": "TEXT",
    "VARCHAR": "VARCHAR(255)",
    "VARCHAR(255)": "VARCHAR(255)",
    "INTEGER": "INTEGER",
    "INT": "INTEGER",
    "REAL": "REAL",
    "FLOAT": "REAL",
    "BOOLEAN": "INTEGER",
    "DATETIME": "TEXT",
    "BLOB": "BLOB",
    "NUMERIC": "NUMERIC",
}


def _is_within(target: Path, base: Path) -> bool:
    try:
        tr = target.resolve()
        br = base.resolve()
        return tr == br or str(tr).startswith(str(br) + os.sep)
    except Exception:
        return False


def _safe_ident(ident: str) -> str:
    s = str(ident or "").strip()
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,62}", s):
        raise ValueError(f"Invalid SQL identifier '{s}'. Use letters, numbers, and underscores only.")
    return s


def _safe_db_rel(raw: str, default_name: str = "app.db") -> str:
    cleaned = str(raw or "").replace("\\", "/").strip().strip("/")
    if not cleaned:
        return default_name
    if "\x00" in cleaned:
        raise ValueError("Invalid database path.")
    parts = [p for p in cleaned.split("/") if p and p != "."]
    if not parts or any(p == ".." for p in parts):
        raise ValueError("Database path cannot traverse parent directories.")
    fname = parts[-1]
    if not any(fname.lower().endswith(ext) for ext in ALLOWED_DB_EXTENSIONS):
        fname = f"{fname}.db"
    if not re.fullmatch(r"[a-zA-Z0-9._-]+\.(db|sqlite|sqlite3)", fname, flags=re.IGNORECASE):
        raise ValueError("Invalid database filename. Use letters, numbers, dots, hyphens, or underscores.")
    safe_dirs = []
    for d in parts[:-1]:
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", d):
            raise ValueError(f"Invalid subfolder name '{d}'.")
        safe_dirs.append(d)
    return "/".join(safe_dirs + [fname])


def _read_env_dict(proj_dir: Path) -> dict[str, str]:
    env_file = proj_dir / ".env"
    out: dict[str, str] = {}
    if not env_file.is_file():
        return out
    try:
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:
        pass
    return out


def _update_env_vars(proj_dir: Path, updates: dict[str, str]) -> None:
    env_file = proj_dir / ".env"
    existing_lines: list[str] = []
    if env_file.is_file():
        existing_lines = env_file.read_text(encoding="utf-8", errors="ignore").splitlines()

    seen: set[str] = set()
    new_lines: list[str] = []
    for line in existing_lines:
        s = line.strip()
        if "=" in s and not s.startswith("#"):
            k = s.split("=", 1)[0].strip()
            if k in updates:
                new_lines.append(f"{k}={updates[k]}")
                seen.add(k)
                continue
        new_lines.append(line)

    for k, v in updates.items():
        if k not in seen:
            new_lines.append(f"{k}={v}")

    env_file.write_text("\n".join(new_lines).strip() + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Project Target Discovery (Studio + Public html)
# ---------------------------------------------------------------------------

def list_all_project_targets() -> list[dict[str, Any]]:
    """Return every Studio app and Public html project folder as selectable DB targets."""
    targets: list[dict[str, Any]] = []

    try:
        from ws_compat.framework_bridge import _resolve_app_dir, list_mounted_apps
        for app in list_mounted_apps():
            slug = str(app.get("slug") or "")
            if not slug:
                continue
            app_dir = _resolve_app_dir(slug, app)
            if app_dir.is_dir():
                folder_lbl = str(app.get("folder") or slug)
                targets.append({
                    "key": f"studio:{slug}",
                    "scope": "studio",
                    "scope_label": "Studio",
                    "project_id": slug,
                    "name": str(app.get("name") or slug),
                    "folder_display": f"ws-content/apps/{folder_lbl}",
                    "dir": app_dir,
                    "framework": str(app.get("framework") or "custom"),
                    "manage_url": f"/ws-admin/app-studio?edit_env={slug}",
                })
    except Exception:
        pass

    try:
        from ws_admin.views_public_html import _resolve_pub_path, list_all_folders
        for rel in list_all_folders():
            if any(part in SKIP_SCAN_DIRS for part in rel.split("/")):
                continue
            ok, p_dir, clean_rel = _resolve_pub_path(rel)
            if ok and p_dir.is_dir():
                targets.append({
                    "key": f"pub:{clean_rel}",
                    "scope": "public_html",
                    "scope_label": "Public html",
                    "project_id": clean_rel,
                    "name": clean_rel,
                    "folder_display": f"public_html/{clean_rel}",
                    "dir": p_dir,
                    "framework": "public_html",
                    "manage_url": f"/ws-admin/public-html?tab=runtime&project={clean_rel}",
                })
    except Exception:
        pass

    return targets


def resolve_project_target(target_key: str) -> dict[str, Any] | None:
    key = str(target_key or "").strip()
    if ":" not in key:
        return None
    for t in list_all_project_targets():
        if t["key"] == key:
            return t
    return None


def _scan_sqlite_files_in_dir(proj_dir: Path, max_depth: int = 3) -> list[Path]:
    found: list[Path] = []
    if not proj_dir.is_dir():
        return found

    def _walk(cur: Path, depth: int) -> None:
        if depth > max_depth:
            return
        try:
            entries = sorted(cur.iterdir(), key=lambda p: p.name.lower())
        except Exception:
            return
        for item in entries:
            if item.is_file() and item.suffix.lower() in ALLOWED_DB_EXTENSIONS:
                if _is_within(item, proj_dir):
                    found.append(item.resolve())
            elif item.is_dir():
                if item.name in SKIP_SCAN_DIRS:
                    continue
                if item.name.startswith(".") and item.name not in (".data", ".db"):
                    continue
                _walk(item, depth + 1)

    _walk(proj_dir, 0)
    return found


def list_project_databases(scope_filter: str = "", project_key_filter: str = "") -> list[dict[str, Any]]:
    """List all SQLite DB files & configured external DB profiles across Studio and Public html."""
    records: list[dict[str, Any]] = []
    for tgt in list_all_project_targets():
        if scope_filter and tgt["scope"] != scope_filter:
            continue
        if project_key_filter and tgt["key"] != project_key_filter:
            continue

        proj_dir: Path = tgt["dir"]
        env_map = _read_env_dict(proj_dir)
        sqlite_files = _scan_sqlite_files_in_dir(proj_dir)
        recorded_paths: set[str] = set()

        for sf in sqlite_files:
            try:
                rel_db = sf.relative_to(proj_dir).as_posix()
            except Exception:
                continue
            recorded_paths.add(str(sf.resolve()))
            try:
                st = sf.stat()
                size_bytes = st.st_size
            except Exception:
                size_bytes = 0
            tbl_count = 0
            try:
                conn = sqlite3.connect(str(sf))
                tbl_count = conn.execute(
                    "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchone()[0]
                conn.close()
            except Exception:
                pass
            records.append({
                "db_id": f"{tgt['key']}|{rel_db}",
                "project_key": tgt["key"],
                "scope": tgt["scope"],
                "scope_label": tgt["scope_label"],
                "project_name": tgt["name"],
                "folder_display": tgt["folder_display"],
                "engine": "sqlite",
                "db_name": rel_db,
                "path": sf,
                "size_bytes": size_bytes,
                "table_count": tbl_count,
                "env_wired": (
                    env_map.get("APP_DB_PATH") == str(sf)
                    or env_map.get("DB_DATABASE") == str(sf)
                    or f"sqlite:///{sf}" in env_map.get("DATABASE_URL", "")
                    or rel_db in env_map.get("DB_STORAGE", "")
                ),
                "manage_url": tgt["manage_url"],
                "browsable": True,
            })

        # Detect external DB configuration in .env (MySQL / PostgreSQL / MariaDB)
        db_conn = env_map.get("DB_CONNECTION", "").lower()
        db_url = env_map.get("DATABASE_URL", "")
        if db_conn in ("mysql", "mariadb", "postgresql", "postgres", "mssql") or (
            db_url and not db_url.startswith("sqlite")
        ):
            eng_lbl = db_conn or db_url.split("://", 1)[0]
            db_target = env_map.get("DB_DATABASE") or "(configured in .env)"
            host_lbl = env_map.get("DB_HOST") or "external"
            records.append({
                "db_id": f"{tgt['key']}|@env",
                "project_key": tgt["key"],
                "scope": tgt["scope"],
                "scope_label": tgt["scope_label"],
                "project_name": tgt["name"],
                "folder_display": tgt["folder_display"],
                "engine": eng_lbl,
                "db_name": f"{db_target} @ {host_lbl}",
                "path": None,
                "size_bytes": 0,
                "table_count": 0,
                "env_wired": True,
                "manage_url": tgt["manage_url"],
                "browsable": False,
            })

    return records


def resolve_project_db_id(db_id: str) -> tuple[dict[str, Any] | None, Path | None, str]:
    raw = str(db_id or "").strip()
    if "|" not in raw:
        return None, None, ""
    proj_key, rel_db = raw.split("|", 1)
    tgt = resolve_project_target(proj_key)
    if not tgt:
        return None, None, ""
    try:
        clean_rel = _safe_db_rel(rel_db)
    except ValueError:
        return None, None, ""
    proj_dir: Path = tgt["dir"]
    db_path = (proj_dir / clean_rel).resolve()
    if not _is_within(db_path, proj_dir) or not db_path.is_file():
        return None, None, ""
    return tgt, db_path, clean_rel


# ---------------------------------------------------------------------------
# Create / Provision / Delete Project Databases
# ---------------------------------------------------------------------------

def create_project_database(
    target_key: str,
    db_engine: str = "sqlite",
    db_filename: str = "app.db",
    initial_table: str = "app_items",
    store_hidden: bool = False,
    ext_host: str = "127.0.0.1",
    ext_port: str = "",
    ext_db_name: str = "",
    ext_user: str = "",
    ext_password: str = "",
    test_remote: bool = False,
) -> tuple[bool, str, str]:
    """
    Create a local SQLite database inside a Studio or Public html project OR
    wire external MySQL/PostgreSQL/MariaDB credentials into its `.env`.
    Returns `(ok, message, db_id)`.
    """
    tgt = resolve_project_target(target_key)
    if not tgt:
        return False, "Select a valid Studio app or Public html project folder.", ""

    proj_dir: Path = tgt["dir"]
    eng = str(db_engine or "sqlite").strip().lower()

    if eng == "sqlite":
        raw_name = str(db_filename or "app.db").strip() or "app.db"
        if store_hidden and "/" not in raw_name and not raw_name.startswith(".data/"):
            raw_name = f".data/{raw_name}"
        try:
            clean_rel = _safe_db_rel(raw_name, "app.db")
        except ValueError as exc:
            return False, str(exc), ""

        db_path = (proj_dir / clean_rel).resolve()
        if not _is_within(db_path, proj_dir):
            return False, "Database path must remain inside the project folder.", ""

        db_path.parent.mkdir(parents=True, exist_ok=True)
        already = db_path.is_file()

        tbl_name = ""
        if str(initial_table or "").strip():
            try:
                tbl_name = _safe_ident(initial_table)
            except ValueError as exc:
                return False, str(exc), ""

        conn = sqlite3.connect(str(db_path))
        try:
            if tbl_name:
                conn.execute(
                    f"CREATE TABLE IF NOT EXISTS {tbl_name} ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "title TEXT NOT NULL, "
                    "payload TEXT DEFAULT '', "
                    "status TEXT DEFAULT 'active', "
                    "created_at TEXT DEFAULT CURRENT_TIMESTAMP)"
                )
            conn.commit()
        finally:
            conn.close()

        _update_env_vars(
            proj_dir,
            {
                "DB_CONNECTION": "sqlite",
                "APP_DB_PATH": str(db_path),
                "DB_DATABASE": str(db_path),
                "DATABASE_URL": f"sqlite:///{db_path}",
                "WORKSHOP_API_BASE": "/ws-json/app/v1",
            },
        )
        if tgt["scope"] == "public_html":
            try:
                from ws_compat.public_html_runtime import save_project_config
                save_project_config(tgt["project_id"], {"db_file": clean_rel})
            except Exception:
                pass

        db_id = f"{tgt['key']}|{clean_rel}"
        verb = "Wired existing SQLite database" if already else "Created SQLite database"
        tbl_note = f" with starter table '{tbl_name}'" if tbl_name else ""
        return True, f"{verb} '{tgt['folder_display']}/{clean_rel}'{tbl_note} and updated .env.", db_id

    if eng in ("mysql", "mariadb", "postgresql", "postgres"):
        norm_eng = "postgresql" if eng in ("postgresql", "postgres") else eng
        default_port = "5432" if norm_eng == "postgresql" else "3306"
        host_val = str(ext_host or "127.0.0.1").strip()
        port_val = str(ext_port or default_port).strip()
        db_val = str(ext_db_name or "").strip()
        user_val = str(ext_user or "").strip()
        pwd_val = str(ext_password or "")
        if not db_val or not host_val:
            return False, "Provide both external Database Host and Database Name.", ""

        if test_remote:
            ok_c, msg_c = test_database_connection({
                "engine": norm_eng,
                "host": host_val,
                "port": int(port_val) if port_val.isdigit() else int(default_port),
                "database": db_val,
                "username": user_val,
                "password": pwd_val,
            })
            if not ok_c:
                return False, f"Connection test failed: {msg_c}", ""

        proto = "postgresql" if norm_eng == "postgresql" else "mysql"
        auth_part = f"{user_val}:{pwd_val}@" if (user_val and pwd_val) else (f"{user_val}@" if user_val else "")
        conn_url = f"{proto}://{auth_part}{host_val}:{port_val}/{db_val}"
        _update_env_vars(
            proj_dir,
            {
                "DB_CONNECTION": norm_eng,
                "DB_HOST": host_val,
                "DB_PORT": port_val,
                "DB_DATABASE": db_val,
                "DB_USERNAME": user_val,
                "DB_PASSWORD": pwd_val,
                "DATABASE_URL": conn_url,
            },
        )
        return True, f"Configured {norm_eng.upper()} database '{db_val}' in {tgt['folder_display']}/.env.", f"{tgt['key']}|@env"

    return False, f"Unsupported database engine '{eng}'.", ""


def _clear_sqlite_env_vars(proj_dir: Path, deleted_db: Path) -> None:
    env_file = proj_dir / ".env"
    if not env_file.is_file():
        return
    del_str = str(deleted_db.resolve())
    try:
        lines = env_file.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return
    kept: list[str] = []
    for line in lines:
        s = line.strip()
        if "=" in s and not s.startswith("#"):
            k, v = s.split("=", 1)
            k_clean = k.strip()
            v_clean = v.strip().strip('"').strip("'")
            if k_clean == "APP_DB_PATH" and v_clean == del_str:
                continue
            if k_clean == "DB_DATABASE" and v_clean == del_str:
                continue
            if k_clean == "DATABASE_URL" and del_str in v_clean:
                continue
            if k_clean == "DB_CONNECTION" and v_clean.lower() == "sqlite":
                continue
        kept.append(line)
    env_file.write_text(("\n".join(kept).strip() + "\n") if kept else "", encoding="utf-8")


def ensure_project_has_database(
    target_key: str,
    db_filename: str = "app.db",
    initial_table: str = "app_items",
) -> tuple[bool, str, str]:
    """Ensure a Studio or Public html project has an active database; creates an isolated SQLite DB only if none exists yet."""
    existing = list_project_databases(project_key_filter=target_key)
    if existing:
        first = existing[0]
        return True, f"Using existing database '{first['db_name']}'.", str(first["db_id"])
    return create_project_database(
        target_key,
        db_engine="sqlite",
        db_filename=db_filename,
        initial_table=initial_table,
    )


def delete_project_database(db_id: str) -> tuple[bool, str]:
    tgt, db_path, rel_db = resolve_project_db_id(db_id)
    if not tgt or not db_path:
        return False, "Target project database file was not found."
    db_path.unlink()
    _clear_sqlite_env_vars(tgt["dir"], db_path)
    return True, f"Deleted SQLite database '{tgt['folder_display']}/{rel_db}'."


# ---------------------------------------------------------------------------
# Per-Project SQLite Schema, Row Browser, SQL Console & .SQL Export
# ---------------------------------------------------------------------------

def _open_ro_rw(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def list_project_tables(db_path: Path) -> list[dict[str, Any]]:
    conn = _open_ro_rw(db_path)
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            tname = str(r["name"])
            q_tbl = _safe_ident(tname)
            cnt = int(conn.execute(f"SELECT COUNT(*) FROM {q_tbl}").fetchone()[0])
            cols = conn.execute(f"PRAGMA table_info({q_tbl})").fetchall()
            out.append({
                "name": tname,
                "rows": cnt,
                "columns": [
                    {
                        "name": str(c["name"]),
                        "type": str(c["type"] or "TEXT"),
                        "pk": bool(c["pk"]),
                        "notnull": bool(c["notnull"]),
                    }
                    for c in cols
                ],
            })
        return out
    finally:
        conn.close()


def browse_project_table(
    db_path: Path,
    table: str,
    page: int = 1,
    limit: int = 40,
    search: str = "",
) -> dict[str, Any]:
    tables = list_project_tables(db_path)
    tbl_meta = next((t for t in tables if t["name"] == table), None)
    if not tbl_meta:
        raise ValueError(f"Table '{table}' does not exist in this database.")

    q_tbl = _safe_ident(table)
    cols = tbl_meta["columns"]
    col_names = [c["name"] for c in cols]
    pk_col = next((c["name"] for c in cols if c["pk"]), "")
    offset = max(0, (max(1, page) - 1) * limit)

    conn = _open_ro_rw(db_path)
    try:
        where_sql = ""
        params: list[Any] = []
        term = str(search or "").strip()
        if term and col_names:
            clauses = [f"CAST({_safe_ident(c)} AS TEXT) LIKE ?" for c in col_names[:8]]
            where_sql = " WHERE " + " OR ".join(clauses)
            params = [f"%{term}%"] * len(clauses)

        total = int(conn.execute(f"SELECT COUNT(*) FROM {q_tbl}{where_sql}", params).fetchone()[0])
        order_sql = f" ORDER BY {_safe_ident(pk_col)} DESC" if pk_col else ""
        q_rows = conn.execute(
            f"SELECT * FROM {q_tbl}{where_sql}{order_sql} LIMIT ? OFFSET ?",
            params + [limit, offset],
        ).fetchall()
        return {
            "columns": cols,
            "pk_col": pk_col,
            "total": total,
            "rows": [dict(r) for r in q_rows],
        }
    finally:
        conn.close()


def insert_project_row(db_path: Path, table: str, values: dict[str, str]) -> int:
    tables = list_project_tables(db_path)
    tbl_meta = next((t for t in tables if t["name"] == table), None)
    if not tbl_meta:
        raise ValueError(f"Table '{table}' does not exist.")
    valid_cols = {c["name"]: c for c in tbl_meta["columns"]}

    cols_to_ins: list[str] = []
    vals_to_ins: list[Any] = []
    for k, v in values.items():
        if k in valid_cols:
            if valid_cols[k]["pk"] and str(v).strip() == "":
                continue
            cols_to_ins.append(_safe_ident(k))
            vals_to_ins.append(v)

    q_tbl = _safe_ident(table)
    conn = _open_ro_rw(db_path)
    try:
        if not cols_to_ins:
            cur = conn.execute(f"INSERT INTO {q_tbl} DEFAULT VALUES")
        else:
            ph = ", ".join("?" for _ in cols_to_ins)
            col_sql = ", ".join(cols_to_ins)
            cur = conn.execute(f"INSERT INTO {q_tbl} ({col_sql}) VALUES ({ph})", vals_to_ins)
        conn.commit()
        return int(cur.lastrowid or 0)
    finally:
        conn.close()


def delete_project_row(db_path: Path, table: str, pk_col: str, pk_val: str) -> int:
    q_tbl = _safe_ident(table)
    q_pk = _safe_ident(pk_col)
    conn = _open_ro_rw(db_path)
    try:
        cur = conn.execute(f"DELETE FROM {q_tbl} WHERE {q_pk} = ?", (pk_val,))
        conn.commit()
        return int(cur.rowcount or 0)
    finally:
        conn.close()


def create_project_table(db_path: Path, table_name: str, columns: list[dict[str, str]]) -> str:
    q_tbl = _safe_ident(table_name)
    col_defs = ["id INTEGER PRIMARY KEY AUTOINCREMENT"]
    seen = {"id"}
    for c in columns:
        cname = str(c.get("name") or "").strip()
        if not cname:
            continue
        q_col = _safe_ident(cname)
        if q_col.lower() in seen:
            continue
        seen.add(q_col.lower())
        raw_t = str(c.get("type") or "TEXT").strip().upper()
        sql_t = ALLOWED_SQL_TYPES.get(raw_t, "TEXT")
        col_defs.append(f"{q_col} {sql_t}")

    conn = _open_ro_rw(db_path)
    try:
        conn.execute(f"CREATE TABLE {q_tbl} ({', '.join(col_defs)})")
        conn.commit()
        return q_tbl
    finally:
        conn.close()


def drop_project_table(db_path: Path, table_name: str) -> None:
    q_tbl = _safe_ident(table_name)
    conn = _open_ro_rw(db_path)
    try:
        conn.execute(f"DROP TABLE IF EXISTS {q_tbl}")
        conn.commit()
    finally:
        conn.close()


def execute_project_sql(db_path: Path, sql_text: str) -> list[dict[str, Any]]:
    from ws_includes.db_manager import _split_sql_statements

    stmts = _split_sql_statements(sql_text)
    if not stmts:
        raise ValueError("No SQL statements entered.")

    conn = _open_ro_rw(db_path)
    results: list[dict[str, Any]] = []
    try:
        for stmt in stmts:
            cur = conn.execute(stmt)
            if cur.description:
                cols = [d[0] for d in cur.description]
                rows = [dict(r) for r in cur.fetchmany(250)]
                results.append({
                    "is_select": True,
                    "columns": cols,
                    "rows": rows,
                    "affected": len(rows),
                })
            else:
                results.append({
                    "is_select": False,
                    "columns": [],
                    "rows": [],
                    "affected": int(cur.rowcount if cur.rowcount >= 0 else 0),
                })
        conn.commit()
        return results
    finally:
        conn.close()


def export_project_sql(db_path: Path) -> str:
    conn = sqlite3.connect(str(db_path))
    try:
        return "\n".join(conn.iterdump()) + "\n"
    finally:
        conn.close()
