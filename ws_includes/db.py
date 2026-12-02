"""
Workshop Universal Database Layer (`ws_includes/db.py`).
Supports SQLite, MySQL, MariaDB, PostgreSQL, Microsoft SQL Server, and Oracle Database
with 100% WordPress 12-table schema parity (`wp_` / `ws_` prefix).
"""

import json
import os
import shutil
import sqlite3
import tempfile
import threading
from pathlib import Path
from typing import Any, Optional

import ws_config
from ws_includes.db_dialects import (
    adapt_sql_and_params,
    get_schema_statements,
    normalize_row,
    open_network_connection,
)

_local = threading.local()
_epoch_lock = threading.Lock()
_CONN_EPOCH = 0


def reset_connections() -> None:
    """Invalidate pooled thread-local connections (used after switching DB backend)."""
    global _CONN_EPOCH
    with _epoch_lock:
        _CONN_EPOCH += 1
    conn = getattr(_local, "conn", None)
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass
        _local.conn = None


def get_connection() -> Any:
    """Return an active connection to the configured database engine."""
    engine = ws_config.WS_DB_ENGINE
    conn = getattr(_local, "conn", None)
    conn_epoch = getattr(_local, "epoch", -1)
    conn_engine = getattr(_local, "engine", "")

    if conn is not None and conn_epoch == _CONN_EPOCH and conn_engine == engine:
        if engine != "sqlite":
            try:
                if hasattr(conn, "ping"):
                    conn.ping(reconnect=True)
            except Exception:
                try:
                    conn.close()
                except Exception:
                    pass
                conn = None
        if conn is not None:
            return conn
    elif conn is not None:
        try:
            conn.close()
        except Exception:
            pass
        _local.conn = None

    if engine != "sqlite":
        cfg = ws_config.get_db_config(mask_password=False)
        net_conn, _ = open_network_connection(cfg)
        _local.conn = net_conn
        _local.engine = engine
        _local.epoch = _CONN_EPOCH
        return net_conn

    db_path = Path(ws_config.WS_DB_PATH)
    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        sq_conn = sqlite3.connect(str(db_path), check_same_thread=False)
        sq_conn.row_factory = sqlite3.Row
        sq_conn.execute("PRAGMA journal_mode=WAL;")
        sq_conn.execute("PRAGMA foreign_keys=ON;")
        try:
            os.chmod(str(db_path), 0o666)
        except Exception:
            pass
        _local.conn = sq_conn
        _local.engine = "sqlite"
        _local.epoch = _CONN_EPOCH
        _local.db_path = str(db_path)
        return sq_conn
    except (sqlite3.OperationalError, OSError):
        fallback = Path(tempfile.gettempdir()) / "workshop.db"
        if db_path.exists() and not fallback.exists():
            try:
                shutil.copy2(db_path, fallback)
            except Exception:
                pass
        sq_conn = sqlite3.connect(str(fallback), check_same_thread=False)
        sq_conn.row_factory = sqlite3.Row
        sq_conn.execute("PRAGMA journal_mode=WAL;")
        sq_conn.execute("PRAGMA foreign_keys=ON;")
        _local.conn = sq_conn
        _local.engine = "sqlite"
        _local.epoch = _CONN_EPOCH
        _local.db_path = str(fallback)
        return sq_conn


def _clean_value(v: Any) -> Any:
    if v is not None and hasattr(v, "read") and callable(v.read):
        try:
            return v.read()
        except Exception:
            return str(v)
    return v


def _row_to_dict(row: Any, description: Any, engine: str) -> dict[str, Any]:
    if isinstance(row, dict):
        raw = {k: _clean_value(v) for k, v in row.items()}
    elif isinstance(row, sqlite3.Row):
        raw = {k: row[k] for k in row.keys()}
    elif description:
        cols = [d[0] for d in description]
        raw = {cols[i]: _clean_value(row[i]) for i in range(len(cols))}
    else:
        return {}
    if engine in ("postgresql", "oracle"):
        return normalize_row(raw)
    return raw


class WSDB:
    """Workshop Multi-Engine Database Wrapper (Python equivalent of $wpdb)."""

    @property
    def prefix(self) -> str:
        return ws_config.WS_TABLE_PREFIX

    @property
    def engine(self) -> str:
        return ws_config.WS_DB_ENGINE

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        engine = ws_config.WS_DB_ENGINE
        conn = get_connection()
        adapted_sql, adapted_params = adapt_sql_and_params(sql, params, engine)
        if engine == "sqlite":
            cur = conn.execute(adapted_sql, adapted_params)
            if cur.description:
                return [_row_to_dict(row, cur.description, engine) for row in cur.fetchall()]
            conn.commit()
            return []

        cur = conn.cursor()
        try:
            cur.execute(adapted_sql, adapted_params)
            if cur.description:
                rows = cur.fetchall()
                return [_row_to_dict(r, cur.description, engine) for r in rows]
            conn.commit()
            return []
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass

    def get_row(self, sql: str, params: tuple = ()) -> Optional[dict[str, Any]]:
        engine = ws_config.WS_DB_ENGINE
        conn = get_connection()
        adapted_sql, adapted_params = adapt_sql_and_params(sql, params, engine)
        if engine == "sqlite":
            cur = conn.execute(adapted_sql, adapted_params)
            row = cur.fetchone()
            return _row_to_dict(row, cur.description, engine) if row else None

        cur = conn.cursor()
        try:
            cur.execute(adapted_sql, adapted_params)
            row = cur.fetchone()
            return _row_to_dict(row, cur.description, engine) if row else None
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass

    def get_var(self, sql: str, params: tuple = ()) -> Any:
        engine = ws_config.WS_DB_ENGINE
        conn = get_connection()
        adapted_sql, adapted_params = adapt_sql_and_params(sql, params, engine)
        if engine == "sqlite":
            cur = conn.execute(adapted_sql, adapted_params)
            row = cur.fetchone()
            return row[0] if row else None

        cur = conn.cursor()
        try:
            cur.execute(adapted_sql, adapted_params)
            row = cur.fetchone()
            if not row:
                return None
            if isinstance(row, dict):
                return _clean_value(next(iter(row.values())))
            return _clean_value(row[0])
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass

    def execute(self, sql: str, params: tuple = ()) -> int:
        engine = ws_config.WS_DB_ENGINE
        conn = get_connection()
        adapted_sql, adapted_params = adapt_sql_and_params(sql, params, engine)
        is_insert = adapted_sql.lstrip().upper().startswith("INSERT")

        if engine == "sqlite":
            cur = conn.execute(adapted_sql, adapted_params)
            conn.commit()
            return int(cur.lastrowid or 0)

        cur = conn.cursor()
        try:
            cur.execute(adapted_sql, adapted_params)
            last_id = 0
            if is_insert:
                if engine in ("mysql", "mariadb"):
                    last_id = int(getattr(cur, "lastrowid", 0) or 0)
                elif engine == "mssql":
                    cur.execute("SELECT CAST(SCOPE_IDENTITY() AS BIGINT) AS lid")
                    r = cur.fetchone()
                    if r:
                        val = r["lid"] if isinstance(r, dict) else r[0]
                        last_id = int(val or 0)
            conn.commit()
            if is_insert and engine == "postgresql":
                cur2 = conn.cursor()
                try:
                    cur2.execute("SELECT LASTVAL() AS lid")
                    r2 = cur2.fetchone()
                    if r2:
                        val = r2["lid"] if isinstance(r2, dict) else r2[0]
                        last_id = int(val or 0)
                except Exception:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                finally:
                    try:
                        cur2.close()
                    except Exception:
                        pass
            return last_id
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass

    def update(self, sql: str, params: tuple = ()) -> int:
        engine = ws_config.WS_DB_ENGINE
        conn = get_connection()
        adapted_sql, adapted_params = adapt_sql_and_params(sql, params, engine)
        if engine == "sqlite":
            cur = conn.execute(adapted_sql, adapted_params)
            conn.commit()
            return int(cur.rowcount or 0)

        cur = conn.cursor()
        try:
            cur.execute(adapted_sql, adapted_params)
            rc = int(cur.rowcount or 0)
            conn.commit()
            return rc
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            try:
                cur.close()
            except Exception:
                pass


wsdb = WSDB()


def _migrate_sqlite_wp_parity(conn: sqlite3.Connection, p: str) -> None:
    """Ensure existing SQLite tables have every canonical WordPress 6.x column."""
    migrations = {
        f"{p}users": [
            ("user_activation_key", "TEXT DEFAULT ''"),
        ],
        f"{p}posts": [
            ("to_ping", "TEXT DEFAULT ''"),
            ("pinged", "TEXT DEFAULT ''"),
            ("post_content_filtered", "TEXT DEFAULT ''"),
        ],
        f"{p}comments": [
            ("comment_date_gmt", "TEXT DEFAULT ''"),
            ("comment_karma", "INTEGER DEFAULT 0"),
        ],
        f"{p}links": [
            ("link_image", "TEXT DEFAULT ''"),
            ("link_owner", "INTEGER DEFAULT 1"),
            ("link_rating", "INTEGER DEFAULT 0"),
            ("link_notes", "TEXT DEFAULT ''"),
            ("link_rss", "TEXT DEFAULT ''"),
        ],
    }
    for tbl, cols in migrations.items():
        try:
            existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
            for col_name, col_def in cols:
                if col_name not in existing:
                    conn.execute(f"ALTER TABLE {tbl} ADD COLUMN {col_name} {col_def}")
        except Exception:
            pass
    conn.commit()


def init_schema() -> None:
    """Initialize all Workshop CMS + WordPress-parity database tables on active engine."""
    engine = ws_config.WS_DB_ENGINE
    p = ws_config.WS_TABLE_PREFIX
    conn = get_connection()
    stmts = get_schema_statements(engine, p)

    if engine == "sqlite":
        for stmt in stmts:
            conn.execute(stmt)
        conn.commit()
        _migrate_sqlite_wp_parity(conn, p)
        return

    cur = conn.cursor()
    try:
        for stmt in stmts:
            cur.execute(stmt)
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        try:
            cur.close()
        except Exception:
            pass


def is_site_installed() -> bool:
    """Return True if core tables exist and at least one administrator/user exists."""
    p = ws_config.WS_TABLE_PREFIX
    try:
        cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}users")
        return bool(cnt and int(cnt) > 0)
    except Exception:
        return False


# --- Options API ---

def get_option(name: str, default: Any = None) -> Any:
    p = ws_config.WS_TABLE_PREFIX
    row = wsdb.get_row(f"SELECT option_value FROM {p}options WHERE option_name = ?", (name,))
    if not row:
        return default
    val = row["option_value"]
    if isinstance(val, str) and (val.startswith("{") or val.startswith("[")):
        try:
            return json.loads(val)
        except Exception:
            return val
    return val


def update_option(name: str, value: Any) -> None:
    p = ws_config.WS_TABLE_PREFIX
    if isinstance(value, (dict, list)):
        stored = json.dumps(value)
    elif isinstance(value, bool):
        stored = "1" if value else "0"
    else:
        stored = "" if value is None else str(value)

    existing = wsdb.get_row(f"SELECT option_id FROM {p}options WHERE option_name = ?", (name,))
    if existing:
        wsdb.update(
            f"UPDATE {p}options SET option_value = ? WHERE option_name = ?",
            (stored, name),
        )
    else:
        wsdb.execute(
            f"INSERT INTO {p}options (option_name, option_value) VALUES (?, ?)",
            (name, stored),
        )


def delete_option(name: str) -> None:
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}options WHERE option_name = ?", (name,))


# --- Post Meta API ---

def get_post_meta(post_id: int, key: str, default: Any = "") -> Any:
    p = ws_config.WS_TABLE_PREFIX
    row = wsdb.get_row(
        f"SELECT meta_value FROM {p}postmeta WHERE post_id = ? AND meta_key = ? ORDER BY meta_id DESC LIMIT 1",
        (post_id, key),
    )
    if not row:
        return default
    val = row["meta_value"]
    if isinstance(val, str) and (val.startswith("{") or val.startswith("[")):
        try:
            return json.loads(val)
        except Exception:
            return val
    return val


def update_post_meta(post_id: int, key: str, value: Any) -> None:
    p = ws_config.WS_TABLE_PREFIX
    stored = json.dumps(value) if isinstance(value, (dict, list)) else str(value)
    existing = wsdb.get_row(
        f"SELECT meta_id FROM {p}postmeta WHERE post_id = ? AND meta_key = ?",
        (post_id, key),
    )
    if existing:
        wsdb.execute(
            f"UPDATE {p}postmeta SET meta_value = ? WHERE meta_id = ?",
            (stored, existing["meta_id"]),
        )
    else:
        wsdb.execute(
            f"INSERT INTO {p}postmeta (post_id, meta_key, meta_value) VALUES (?, ?, ?)",
            (post_id, key, stored),
        )


def delete_post_meta(post_id: int, key: str) -> None:
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}postmeta WHERE post_id = ? AND meta_key = ?", (post_id, key))


# --- User Meta API ---

def get_user_meta(user_id: int, key: str, default: Any = "") -> Any:
    p = ws_config.WS_TABLE_PREFIX
    row = wsdb.get_row(
        f"SELECT meta_value FROM {p}usermeta WHERE user_id = ? AND meta_key = ? ORDER BY umeta_id DESC LIMIT 1",
        (user_id, key),
    )
    if not row:
        return default
    val = row["meta_value"]
    if isinstance(val, str) and (val.startswith("{") or val.startswith("[")):
        try:
            return json.loads(val)
        except Exception:
            return val
    return val


def update_user_meta(user_id: int, key: str, value: Any) -> None:
    p = ws_config.WS_TABLE_PREFIX
    stored = json.dumps(value) if isinstance(value, (dict, list)) else str(value)
    existing = wsdb.get_row(
        f"SELECT umeta_id FROM {p}usermeta WHERE user_id = ? AND meta_key = ?",
        (user_id, key),
    )
    if existing:
        wsdb.execute(
            f"UPDATE {p}usermeta SET meta_value = ? WHERE umeta_id = ?",
            (stored, existing["umeta_id"]),
        )
    else:
        wsdb.execute(
            f"INSERT INTO {p}usermeta (user_id, meta_key, meta_value) VALUES (?, ?, ?)",
            (user_id, key, stored),
        )


def delete_user_meta(user_id: int, key: str) -> None:
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}usermeta WHERE user_id = ? AND meta_key = ?", (user_id, key))


# --- Revisions API ---

def save_post_revision(post_id: int, author_id: int, now_str: str) -> int | None:
    p = ws_config.WS_TABLE_PREFIX
    orig = wsdb.get_row(f"SELECT * FROM {p}posts WHERE ID = ?", (post_id,))
    if not orig or orig.get("post_type") not in ("post", "page"):
        return None
    rev_id = wsdb.execute(
        f"""
        INSERT INTO {p}posts (
            post_author, post_date, post_date_gmt, post_content, post_title,
            post_excerpt, post_status, comment_status, post_name,
            post_modified, post_modified_gmt, post_parent, post_type
        ) VALUES (?, ?, ?, ?, ?, ?, 'inherit', 'closed', ?, ?, ?, ?, 'revision')
        """,
        (
            author_id,
            now_str,
            now_str,
            orig["post_content"],
            orig["post_title"],
            orig["post_excerpt"],
            f"{post_id}-revision-v1",
            now_str,
            now_str,
            post_id,
        ),
    )
    return rev_id


def get_post_revisions(post_id: int) -> list[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(
        f"""
        SELECT r.*, u.display_name AS author_name FROM {p}posts r
        LEFT JOIN {p}users u ON r.post_author = u.ID
        WHERE r.post_parent = ? AND r.post_type = 'revision'
        ORDER BY r.ID DESC
        """,
        (post_id,),
    )
