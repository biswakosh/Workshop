"""
Workshop Database Layer (`ws_includes/db.py`).
SQLite-backed relational schema mirroring WordPress tables with `ws_` prefix.
"""

import json
import os
import shutil
import sqlite3
import threading
from pathlib import Path
from typing import Any, Optional

import ws_config

_local = threading.local()


def get_connection() -> sqlite3.Connection:
    db_path = Path(ws_config.WS_DB_PATH)
    conn = getattr(_local, "conn", None)
    if conn is not None:
        return conn

    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            os.chmod(str(db_path), 0o666)
        except Exception:
            pass
        _local.conn = conn
        _local.db_path = str(db_path)
        return conn
    except sqlite3.OperationalError:
        fallback = Path("/tmp/workshop.db")
        if db_path.exists() and not fallback.exists():
            try:
                shutil.copy2(db_path, fallback)
            except Exception:
                pass
        conn = sqlite3.connect(str(fallback), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        _local.conn = conn
        _local.db_path = str(fallback)
        return conn


class WSDB:
    """Workshop Database Wrapper (Python equivalent of $wpdb)."""

    prefix = ws_config.WS_TABLE_PREFIX

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        conn = get_connection()
        cur = conn.execute(sql, params)
        if cur.description:
            return [dict(row) for row in cur.fetchall()]
        conn.commit()
        return []

    def get_row(self, sql: str, params: tuple = ()) -> Optional[dict[str, Any]]:
        conn = get_connection()
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row else None

    def get_var(self, sql: str, params: tuple = ()) -> Any:
        conn = get_connection()
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row else None

    def execute(self, sql: str, params: tuple = ()) -> int:
        conn = get_connection()
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid

    def update(self, sql: str, params: tuple = ()) -> int:
        conn = get_connection()
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.rowcount


wsdb = WSDB()


def init_schema() -> None:
    """Initialize all Workshop CMS database tables."""
    conn = get_connection()
    p = ws_config.WS_TABLE_PREFIX
    conn.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS {p}users (
            ID INTEGER PRIMARY KEY AUTOINCREMENT,
            user_login TEXT UNIQUE NOT NULL,
            user_pass TEXT NOT NULL,
            user_nicename TEXT NOT NULL,
            user_email TEXT NOT NULL,
            user_url TEXT DEFAULT '',
            user_registered TEXT NOT NULL,
            user_activation_key TEXT DEFAULT '',
            user_status INTEGER DEFAULT 0,
            display_name TEXT NOT NULL,
            user_role TEXT DEFAULT 'subscriber',
            avatar_url TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS {p}usermeta (
            umeta_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            meta_key TEXT NOT NULL,
            meta_value TEXT DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES {p}users(ID) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS {p}options (
            option_id INTEGER PRIMARY KEY AUTOINCREMENT,
            option_name TEXT UNIQUE NOT NULL,
            option_value TEXT DEFAULT '',
            autoload TEXT DEFAULT 'yes'
        );

        CREATE TABLE IF NOT EXISTS {p}posts (
            ID INTEGER PRIMARY KEY AUTOINCREMENT,
            post_author INTEGER NOT NULL DEFAULT 1,
            post_date TEXT NOT NULL,
            post_date_gmt TEXT NOT NULL,
            post_content TEXT DEFAULT '',
            post_title TEXT NOT NULL,
            post_excerpt TEXT DEFAULT '',
            post_status TEXT DEFAULT 'publish',
            comment_status TEXT DEFAULT 'open',
            ping_status TEXT DEFAULT 'open',
            post_password TEXT DEFAULT '',
            post_name TEXT NOT NULL,
            post_modified TEXT NOT NULL,
            post_modified_gmt TEXT NOT NULL,
            post_parent INTEGER DEFAULT 0,
            guid TEXT DEFAULT '',
            menu_order INTEGER DEFAULT 0,
            post_type TEXT DEFAULT 'post',
            post_mime_type TEXT DEFAULT '',
            comment_count INTEGER DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_{p}posts_type_status ON {p}posts(post_type, post_status);
        CREATE INDEX IF NOT EXISTS idx_{p}posts_name ON {p}posts(post_name);

        CREATE TABLE IF NOT EXISTS {p}postmeta (
            meta_id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            meta_key TEXT NOT NULL,
            meta_value TEXT DEFAULT '',
            FOREIGN KEY (post_id) REFERENCES {p}posts(ID) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS {p}comments (
            comment_ID INTEGER PRIMARY KEY AUTOINCREMENT,
            comment_post_ID INTEGER NOT NULL,
            comment_author TEXT NOT NULL,
            comment_author_email TEXT DEFAULT '',
            comment_author_url TEXT DEFAULT '',
            comment_author_IP TEXT DEFAULT '127.0.0.1',
            comment_date TEXT NOT NULL,
            comment_content TEXT NOT NULL,
            comment_approved TEXT DEFAULT '1',
            comment_agent TEXT DEFAULT '',
            comment_type TEXT DEFAULT 'comment',
            comment_parent INTEGER DEFAULT 0,
            user_id INTEGER DEFAULT 0,
            FOREIGN KEY (comment_post_ID) REFERENCES {p}posts(ID) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS {p}terms (
            term_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            term_group INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS {p}term_taxonomy (
            term_taxonomy_id INTEGER PRIMARY KEY AUTOINCREMENT,
            term_id INTEGER NOT NULL,
            taxonomy TEXT NOT NULL,
            description TEXT DEFAULT '',
            parent INTEGER DEFAULT 0,
            count INTEGER DEFAULT 0,
            FOREIGN KEY (term_id) REFERENCES {p}terms(term_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS {p}term_relationships (
            object_id INTEGER NOT NULL,
            term_taxonomy_id INTEGER NOT NULL,
            term_order INTEGER DEFAULT 0,
            PRIMARY KEY (object_id, term_taxonomy_id),
            FOREIGN KEY (object_id) REFERENCES {p}posts(ID) ON DELETE CASCADE,
            FOREIGN KEY (term_taxonomy_id) REFERENCES {p}term_taxonomy(term_taxonomy_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS {p}links (
            link_id INTEGER PRIMARY KEY AUTOINCREMENT,
            link_url TEXT NOT NULL,
            link_name TEXT NOT NULL,
            link_description TEXT DEFAULT '',
            link_visible TEXT DEFAULT 'Y',
            link_rel TEXT DEFAULT '',
            link_target TEXT DEFAULT '_blank',
            link_updated TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS {p}app_passwords (
            uuid TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL,
            last_used TEXT DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES {p}users(ID) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS {p}sessions (
            session_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES {p}users(ID) ON DELETE CASCADE
        );
        """
    )
    # Safe column migration for existing DBs
    try:
        cols = [r["name"] for r in wsdb.query(f"PRAGMA table_info({p}users)")]
        if "user_activation_key" not in cols:
            conn.execute(f"ALTER TABLE {p}users ADD COLUMN user_activation_key TEXT DEFAULT ''")
    except Exception:
        pass
    conn.commit()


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
    wsdb.execute(
        f"""
        INSERT INTO {p}options (option_name, option_value)
        VALUES (?, ?)
        ON CONFLICT(option_name) DO UPDATE SET option_value = excluded.option_value
        """,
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
