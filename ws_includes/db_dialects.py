"""
Workshop Universal Multi-Database Dialect & WordPress MySQL Parity Engine (`ws_includes/db_dialects.py`).

Supports connecting Workshop CMS to any popular database engine with 1-to-1 WordPress schema parity:
- SQLite (`sqlite`) — Built-in zero-config local database
- MySQL (`mysql`) — Native WordPress MySQL 5.7/8.0 (`ENGINE=InnoDB`, `utf8mb4_unicode_ci`)
- MariaDB (`mariadb`) — Drop-in open-source MySQL fork (`ENGINE=InnoDB`, `utf8mb4_unicode_ci`)
- PostgreSQL (`postgresql`) — Postgres / Supabase / Neon / Cloud SQL / CockroachDB
- Microsoft SQL Server (`mssql`) — SQL Server / Azure SQL
- Oracle Database (`oracle`) — Oracle 19c / 21c / 23ai Thin Mode
"""

import importlib
import re
import sys
import time
from pathlib import Path
from typing import Any

_VENDOR_DIR = Path(__file__).resolve().parent.parent / "ws_vendor"
if _VENDOR_DIR.is_dir() and str(_VENDOR_DIR) not in sys.path:
    sys.path.insert(0, str(_VENDOR_DIR))

SUPPORTED_DATABASES: dict[str, dict[str, Any]] = {
    "sqlite": {
        "label": "SQLite (Built-in)",
        "driver": "sqlite3",
        "default_port": 0,
        "needs_network": False,
        "badge": "Zero-Config Local",
        "description": "Fast embedded file database stored directly inside ws-content/.",
    },
    "mysql": {
        "label": "MySQL 5.7 / 8.0+",
        "driver": "pymysql",
        "default_port": 3306,
        "needs_network": True,
        "badge": "WordPress Native",
        "description": "Exact WordPress MySQL InnoDB utf8mb4_unicode_ci schema match.",
    },
    "mariadb": {
        "label": "MariaDB 10 / 11+",
        "driver": "pymysql",
        "default_port": 3306,
        "needs_network": True,
        "badge": "Open-Source MySQL",
        "description": "High-performance drop-in MySQL replacement with full wp_ parity.",
    },
    "postgresql": {
        "label": "PostgreSQL (Postgres / Supabase / Neon)",
        "driver": "psycopg2",
        "default_port": 5432,
        "needs_network": True,
        "badge": "Enterprise ACID",
        "description": "Production PostgreSQL with SSL support and full WordPress table mapping.",
    },
    "mssql": {
        "label": "Microsoft SQL Server / Azure SQL",
        "driver": "pytds / pymssql",
        "default_port": 1433,
        "needs_network": True,
        "badge": "Enterprise Windows",
        "description": "Enterprise T-SQL engine with WordPress-matched table schema.",
    },
    "oracle": {
        "label": "Oracle Database (19c / 21c / 23ai)",
        "driver": "oracledb",
        "default_port": 1521,
        "needs_network": True,
        "badge": "Enterprise Thin Client",
        "description": "Pure Python Oracle Thin Mode connection without external client libs.",
    },
}

# Exact WordPress 6.x Core Table + Column specification for parity auditing
WP_CORE_TABLES: dict[str, list[str]] = {
    "users": [
        "ID", "user_login", "user_pass", "user_nicename", "user_email",
        "user_url", "user_registered", "user_activation_key", "user_status", "display_name",
    ],
    "usermeta": ["umeta_id", "user_id", "meta_key", "meta_value"],
    "options": ["option_id", "option_name", "option_value", "autoload"],
    "posts": [
        "ID", "post_author", "post_date", "post_date_gmt", "post_content", "post_title",
        "post_excerpt", "post_status", "comment_status", "ping_status", "post_password",
        "post_name", "to_ping", "pinged", "post_modified", "post_modified_gmt",
        "post_content_filtered", "post_parent", "guid", "menu_order", "post_type",
        "post_mime_type", "comment_count",
    ],
    "postmeta": ["meta_id", "post_id", "meta_key", "meta_value"],
    "comments": [
        "comment_ID", "comment_post_ID", "comment_author", "comment_author_email",
        "comment_author_url", "comment_author_IP", "comment_date", "comment_date_gmt",
        "comment_content", "comment_karma", "comment_approved", "comment_agent",
        "comment_type", "comment_parent", "user_id",
    ],
    "commentmeta": ["meta_id", "comment_id", "meta_key", "meta_value"],
    "terms": ["term_id", "name", "slug", "term_group"],
    "term_taxonomy": ["term_taxonomy_id", "term_id", "taxonomy", "description", "parent", "count"],
    "term_relationships": ["object_id", "term_taxonomy_id", "term_order"],
    "termmeta": ["meta_id", "term_id", "meta_key", "meta_value"],
    "links": [
        "link_id", "link_url", "link_name", "link_image", "link_target",
        "link_description", "link_visible", "link_owner", "link_rating",
        "link_updated", "link_rel", "link_notes", "link_rss",
    ],
}

# Canonical WordPress casing normalization for case-folding DBs (PostgreSQL / Oracle)
_WP_CANONICAL_COLUMNS: dict[str, str] = {}
for _cols in WP_CORE_TABLES.values():
    for _c in _cols:
        _WP_CANONICAL_COLUMNS[_c.lower()] = _c
_WP_CANONICAL_COLUMNS.update({
    "user_role": "user_role",
    "avatar_url": "avatar_url",
    "uuid": "uuid",
    "session_id": "session_id",
    "created_at": "created_at",
    "expires_at": "expires_at",
    "last_used": "last_used",
    "password_hash": "password_hash",
    "author_name": "author_name",
    "id": "ID",
})


def normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize column casing from PostgreSQL/Oracle back to WordPress canonical column names."""
    out: dict[str, Any] = {}
    for k, v in row.items():
        low = str(k).lower()
        canon = _WP_CANONICAL_COLUMNS.get(low, low if str(k).isupper() else k)
        out[canon] = v
    return out


def is_driver_available(engine: str) -> bool:
    info = SUPPORTED_DATABASES.get(engine)
    if not info:
        return False
    if engine == "sqlite":
        return True
    if engine in ("mysql", "mariadb"):
        try:
            importlib.import_module("pymysql")
            return True
        except Exception:
            return False
    if engine == "postgresql":
        for mod in ("psycopg2", "pg8000"):
            try:
                importlib.import_module(mod)
                return True
            except Exception:
                pass
        return False
    if engine == "mssql":
        for mod in ("pymssql", "pytds"):
            try:
                importlib.import_module(mod)
                return True
            except Exception:
                pass
        return False
    if engine == "oracle":
        try:
            importlib.import_module("oracledb")
            return True
        except Exception:
            return False
    return False


def validate_prefix(prefix: str) -> str:
    cleaned = (prefix or "ws_").strip()
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,19}", cleaned):
        raise ValueError("Table prefix must start with a letter and contain only letters, digits, or underscores.")
    return cleaned


def adapt_sql_and_params(sql: str, params: tuple[Any, ...], engine: str) -> tuple[str, tuple[Any, ...]]:
    """Translate `?` placeholders and LIMIT/OFFSET syntax cleanly across all 6 DB engines."""
    if engine == "sqlite":
        return sql, params

    out_sql = sql
    out_params = list(params)

    # Translate `LIMIT ? OFFSET ?` for MSSQL and Oracle 12c+
    if engine in ("mssql", "oracle"):
        m_lo = re.search(r"\bLIMIT\s+\?\s+OFFSET\s+\?\s*$", out_sql, re.IGNORECASE)
        if m_lo and len(out_params) >= 2:
            lim_val = out_params[-2]
            off_val = out_params[-1]
            out_params[-2] = off_val
            out_params[-1] = lim_val
            out_sql = out_sql[: m_lo.start()] + "OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
        else:
            m_l = re.search(r"\bLIMIT\s+(\d+)\s*$", out_sql, re.IGNORECASE)
            if m_l:
                n = int(m_l.group(1))
                out_sql = out_sql[: m_l.start()] + f"OFFSET 0 ROWS FETCH NEXT {n} ROWS ONLY"

    # Replace unquoted `?` placeholders safely without touching string literals
    target_chars: list[str] = []
    in_single = False
    in_double = False
    param_idx = 0
    i = 0
    while i < len(out_sql):
        ch = out_sql[i]
        if ch == "'" and not in_double:
            if in_single and i + 1 < len(out_sql) and out_sql[i + 1] == "'":
                target_chars.append("''")
                i += 2
                continue
            in_single = not in_single
            target_chars.append(ch)
        elif ch == '"' and not in_single:
            in_double = not in_double
            target_chars.append(ch)
        elif ch == "?" and not in_single and not in_double:
            param_idx += 1
            if engine == "oracle":
                target_chars.append(f":{param_idx}")
            else:
                target_chars.append("%s")
        else:
            target_chars.append(ch)
        i += 1

    return "".join(target_chars), tuple(out_params)


def open_network_connection(cfg: dict[str, Any]) -> tuple[Any, str]:
    """Open a real DB-API connection for MySQL, MariaDB, PostgreSQL, MSSQL, or Oracle."""
    engine = str(cfg.get("engine", "sqlite")).lower().strip()
    host = str(cfg.get("host", "127.0.0.1")).strip() or "127.0.0.1"
    port = int(cfg.get("port") or SUPPORTED_DATABASES.get(engine, {}).get("default_port", 0))
    dbname = str(cfg.get("database", "")).strip()
    user = str(cfg.get("user", "")).strip()
    password = str(cfg.get("password", ""))
    ssl_mode = bool(cfg.get("ssl", False))

    if engine in ("mysql", "mariadb"):
        import pymysql
        kwargs: dict[str, Any] = {
            "host": host,
            "port": port or 3306,
            "user": user,
            "password": password,
            "database": dbname,
            "charset": "utf8mb4",
            "connect_timeout": 8,
            "cursorclass": pymysql.cursors.DictCursor,
            "autocommit": False,
        }
        if ssl_mode:
            kwargs["ssl"] = {"ssl": {}}
        conn = pymysql.connect(**kwargs)
        with conn.cursor() as cur:
            cur.execute("SELECT VERSION() AS v")
            ver = str((cur.fetchone() or {}).get("v", "MySQL/MariaDB"))
        return conn, ver

    if engine == "postgresql":
        try:
            import psycopg2
            import psycopg2.extras
            kwargs = {
                "host": host,
                "port": port or 5432,
                "user": user,
                "password": password,
                "dbname": dbname,
                "connect_timeout": 8,
                "cursor_factory": psycopg2.extras.RealDictCursor,
            }
            if ssl_mode:
                kwargs["sslmode"] = "require"
            conn = psycopg2.connect(**kwargs)
            with conn.cursor() as cur:
                cur.execute("SELECT version() AS v")
                ver = str((cur.fetchone() or {}).get("v", "PostgreSQL")).split(",")[0]
            return conn, ver
        except ImportError:
            import pg8000.dbapi
            pg_kwargs: dict[str, Any] = {
                "host": host,
                "port": port or 5432,
                "user": user,
                "password": password,
                "database": dbname,
                "timeout": 8,
            }
            if ssl_mode:
                import ssl
                pg_kwargs["ssl_context"] = ssl.create_default_context()
            conn = pg8000.dbapi.connect(**pg_kwargs)
            with conn.cursor() as cur:
                cur.execute("SELECT version()")
                ver = str((cur.fetchone() or ["PostgreSQL"])[0]).split(",")[0]
            return conn, f"{ver} (pg8000)"

    if engine == "mssql":
        try:
            import pymssql
            conn = pymssql.connect(
                server=host,
                port=str(port or 1433),
                user=user,
                password=password,
                database=dbname,
                login_timeout=8,
                as_dict=True,
            )
            with conn.cursor() as cur:
                cur.execute("SELECT @@VERSION AS v")
                ver = str((cur.fetchone() or {}).get("v", "SQL Server")).splitlines()[0]
            return conn, ver
        except ImportError:
            import pytds
            conn = pytds.connect(
                server=host,
                port=port or 1433,
                user=user,
                password=password,
                database=dbname,
                login_timeout=8,
                timeout=8,
                as_dict=True,
            )
            with conn.cursor() as cur:
                cur.execute("SELECT @@VERSION AS v")
                row = cur.fetchone()
                raw_v = row.get("v", "SQL Server") if isinstance(row, dict) else (row[0] if row else "SQL Server")
                ver = str(raw_v).splitlines()[0]
            return conn, f"{ver} (pytds)"

    if engine == "oracle":
        import oracledb
        dsn = f"{host}:{port or 1521}/{dbname}"
        conn = oracledb.connect(user=user, password=password, dsn=dsn)
        ver = f"Oracle Database {conn.version}"
        return conn, ver

    raise ValueError(f"Unsupported network database engine: {engine}")


def test_database_connection(cfg: dict[str, Any]) -> tuple[bool, str]:
    """Verify database connectivity and measure handshake latency."""
    engine = str(cfg.get("engine", "sqlite")).lower().strip()
    t0 = time.time()
    if engine == "sqlite":
        import sqlite3
        from pathlib import Path
        db_path = Path(str(cfg.get("sqlite_path", "")).strip() or "ws-content/workshop.db")
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(db_path), timeout=5)
            ver = conn.execute("SELECT sqlite_version()").fetchone()[0]
            conn.close()
            ms = int((time.time() - t0) * 1000)
            return True, f"Connected to SQLite {ver} at {db_path} ({ms} ms)"
        except Exception as exc:
            return False, f"SQLite connection failed: {exc}"

    try:
        conn, ver = open_network_connection(cfg)
        conn.close()
        ms = int((time.time() - t0) * 1000)
        return True, f"Connected to {ver} ({ms} ms)"
    except Exception as exc:
        return False, f"{engine.upper()} connection failed: {exc}"


def get_schema_statements(engine: str, p: str) -> list[str]:
    """
    Generate WordPress MySQL-parity DDL statements tailored to the selected database dialect.
    Supports: sqlite, mysql, mariadb, postgresql, mssql, oracle.
    """
    p = validate_prefix(p)
    engine = (engine or "sqlite").lower().strip()

    if engine in ("mysql", "mariadb"):
        tail = " ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
        return [
            f"""CREATE TABLE IF NOT EXISTS `{p}users` (
                `ID` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `user_login` VARCHAR(60) NOT NULL DEFAULT '',
                `user_pass` VARCHAR(255) NOT NULL DEFAULT '',
                `user_nicename` VARCHAR(50) NOT NULL DEFAULT '',
                `user_email` VARCHAR(100) NOT NULL DEFAULT '',
                `user_url` VARCHAR(100) NOT NULL DEFAULT '',
                `user_registered` VARCHAR(32) NOT NULL DEFAULT '',
                `user_activation_key` VARCHAR(255) NOT NULL DEFAULT '',
                `user_status` INT NOT NULL DEFAULT 0,
                `display_name` VARCHAR(250) NOT NULL DEFAULT '',
                `user_role` VARCHAR(64) NOT NULL DEFAULT 'subscriber',
                `avatar_url` VARCHAR(500) NOT NULL DEFAULT '',
                PRIMARY KEY (`ID`),
                UNIQUE KEY `user_login_key` (`user_login`),
                KEY `user_nicename` (`user_nicename`),
                KEY `user_email` (`user_email`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}usermeta` (
                `umeta_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `user_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `meta_key` VARCHAR(255) DEFAULT NULL,
                `meta_value` LONGTEXT,
                PRIMARY KEY (`umeta_id`),
                KEY `user_id` (`user_id`),
                KEY `meta_key` (`meta_key`(191))
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}options` (
                `option_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `option_name` VARCHAR(191) NOT NULL DEFAULT '',
                `option_value` LONGTEXT NOT NULL,
                `autoload` VARCHAR(20) NOT NULL DEFAULT 'yes',
                PRIMARY KEY (`option_id`),
                UNIQUE KEY `option_name` (`option_name`),
                KEY `autoload` (`autoload`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}posts` (
                `ID` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `post_author` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `post_date` VARCHAR(32) NOT NULL DEFAULT '',
                `post_date_gmt` VARCHAR(32) NOT NULL DEFAULT '',
                `post_content` LONGTEXT NOT NULL,
                `post_title` TEXT NOT NULL,
                `post_excerpt` TEXT NOT NULL,
                `post_status` VARCHAR(20) NOT NULL DEFAULT 'publish',
                `comment_status` VARCHAR(20) NOT NULL DEFAULT 'open',
                `ping_status` VARCHAR(20) NOT NULL DEFAULT 'open',
                `post_password` VARCHAR(255) NOT NULL DEFAULT '',
                `post_name` VARCHAR(200) NOT NULL DEFAULT '',
                `to_ping` TEXT,
                `pinged` TEXT,
                `post_modified` VARCHAR(32) NOT NULL DEFAULT '',
                `post_modified_gmt` VARCHAR(32) NOT NULL DEFAULT '',
                `post_content_filtered` LONGTEXT,
                `post_parent` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `guid` VARCHAR(255) NOT NULL DEFAULT '',
                `menu_order` INT NOT NULL DEFAULT 0,
                `post_type` VARCHAR(20) NOT NULL DEFAULT 'post',
                `post_mime_type` VARCHAR(100) NOT NULL DEFAULT '',
                `comment_count` BIGINT NOT NULL DEFAULT 0,
                PRIMARY KEY (`ID`),
                KEY `post_name` (`post_name`(191)),
                KEY `type_status_date` (`post_type`, `post_status`, `post_date`, `ID`),
                KEY `post_parent` (`post_parent`),
                KEY `post_author` (`post_author`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}postmeta` (
                `meta_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `post_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `meta_key` VARCHAR(255) DEFAULT NULL,
                `meta_value` LONGTEXT,
                PRIMARY KEY (`meta_id`),
                KEY `post_id` (`post_id`),
                KEY `meta_key` (`meta_key`(191))
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}comments` (
                `comment_ID` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `comment_post_ID` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `comment_author` TINYTEXT NOT NULL,
                `comment_author_email` VARCHAR(100) NOT NULL DEFAULT '',
                `comment_author_url` VARCHAR(200) NOT NULL DEFAULT '',
                `comment_author_IP` VARCHAR(100) NOT NULL DEFAULT '127.0.0.1',
                `comment_date` VARCHAR(32) NOT NULL DEFAULT '',
                `comment_date_gmt` VARCHAR(32) NOT NULL DEFAULT '',
                `comment_content` TEXT NOT NULL,
                `comment_karma` INT NOT NULL DEFAULT 0,
                `comment_approved` VARCHAR(20) NOT NULL DEFAULT '1',
                `comment_agent` VARCHAR(255) NOT NULL DEFAULT '',
                `comment_type` VARCHAR(20) NOT NULL DEFAULT 'comment',
                `comment_parent` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `user_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                PRIMARY KEY (`comment_ID`),
                KEY `comment_post_ID` (`comment_post_ID`),
                KEY `comment_approved_date_gmt` (`comment_approved`, `comment_date_gmt`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}commentmeta` (
                `meta_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `comment_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `meta_key` VARCHAR(255) DEFAULT NULL,
                `meta_value` LONGTEXT,
                PRIMARY KEY (`meta_id`),
                KEY `comment_id` (`comment_id`),
                KEY `meta_key` (`meta_key`(191))
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}terms` (
                `term_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `name` VARCHAR(200) NOT NULL DEFAULT '',
                `slug` VARCHAR(200) NOT NULL DEFAULT '',
                `term_group` BIGINT NOT NULL DEFAULT 0,
                PRIMARY KEY (`term_id`),
                UNIQUE KEY `slug` (`slug`(191)),
                KEY `name` (`name`(191))
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}term_taxonomy` (
                `term_taxonomy_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `taxonomy` VARCHAR(32) NOT NULL DEFAULT '',
                `description` LONGTEXT NOT NULL,
                `parent` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `count` BIGINT NOT NULL DEFAULT 0,
                PRIMARY KEY (`term_taxonomy_id`),
                UNIQUE KEY `term_id_taxonomy` (`term_id`, `taxonomy`),
                KEY `taxonomy` (`taxonomy`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}term_relationships` (
                `object_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `term_taxonomy_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `term_order` INT NOT NULL DEFAULT 0,
                PRIMARY KEY (`object_id`, `term_taxonomy_id`),
                KEY `term_taxonomy_id` (`term_taxonomy_id`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}termmeta` (
                `meta_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `term_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                `meta_key` VARCHAR(255) DEFAULT NULL,
                `meta_value` LONGTEXT,
                PRIMARY KEY (`meta_id`),
                KEY `term_id` (`term_id`),
                KEY `meta_key` (`meta_key`(191))
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}links` (
                `link_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `link_url` VARCHAR(255) NOT NULL DEFAULT '',
                `link_name` VARCHAR(255) NOT NULL DEFAULT '',
                `link_image` VARCHAR(255) NOT NULL DEFAULT '',
                `link_target` VARCHAR(25) NOT NULL DEFAULT '_blank',
                `link_description` VARCHAR(255) NOT NULL DEFAULT '',
                `link_visible` VARCHAR(20) NOT NULL DEFAULT 'Y',
                `link_owner` BIGINT UNSIGNED NOT NULL DEFAULT 1,
                `link_rating` INT NOT NULL DEFAULT 0,
                `link_updated` VARCHAR(32) NOT NULL DEFAULT '',
                `link_rel` VARCHAR(255) NOT NULL DEFAULT '',
                `link_notes` MEDIUMTEXT,
                `link_rss` VARCHAR(255) NOT NULL DEFAULT '',
                PRIMARY KEY (`link_id`),
                KEY `link_visible` (`link_visible`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}app_passwords` (
                `uuid` VARCHAR(64) NOT NULL,
                `user_id` BIGINT UNSIGNED NOT NULL,
                `name` VARCHAR(255) NOT NULL,
                `password_hash` VARCHAR(255) NOT NULL,
                `created_at` VARCHAR(32) NOT NULL,
                `last_used` VARCHAR(32) DEFAULT '',
                PRIMARY KEY (`uuid`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}sessions` (
                `session_id` VARCHAR(128) NOT NULL,
                `user_id` BIGINT UNSIGNED NOT NULL,
                `created_at` VARCHAR(32) NOT NULL,
                `expires_at` VARCHAR(32) NOT NULL,
                PRIMARY KEY (`session_id`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}app_collections` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `slug` VARCHAR(191) NOT NULL,
                `label` VARCHAR(255) NOT NULL,
                `schema_json` LONGTEXT,
                `public_read` INT DEFAULT 0,
                `created_at` VARCHAR(32) NOT NULL,
                PRIMARY KEY (`id`),
                UNIQUE KEY `slug` (`slug`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}app_records` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `collection_slug` VARCHAR(191) NOT NULL,
                `data_json` LONGTEXT NOT NULL,
                `owner_id` BIGINT DEFAULT 0,
                `created_at` VARCHAR(32) NOT NULL,
                `updated_at` VARCHAR(32) NOT NULL,
                PRIMARY KEY (`id`),
                KEY `collection_slug` (`collection_slug`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}app_keys` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `name` VARCHAR(255) NOT NULL,
                `key_prefix` VARCHAR(64) NOT NULL,
                `key_hash` VARCHAR(191) NOT NULL,
                `scopes` VARCHAR(255) DEFAULT 'read,write',
                `user_id` BIGINT UNSIGNED NOT NULL,
                `created_at` VARCHAR(32) NOT NULL,
                `last_used` VARCHAR(32) DEFAULT '',
                PRIMARY KEY (`id`),
                UNIQUE KEY `key_hash` (`key_hash`)
            ){tail}""",
            f"""CREATE TABLE IF NOT EXISTS `{p}app_webhooks` (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `event_name` VARCHAR(191) NOT NULL,
                `target_url` VARCHAR(500) NOT NULL,
                `secret` VARCHAR(255) DEFAULT '',
                `active` INT DEFAULT 1,
                `created_at` VARCHAR(32) NOT NULL,
                PRIMARY KEY (`id`)
            ){tail}""",
        ]

    if engine == "postgresql":
        return [
            f"""CREATE TABLE IF NOT EXISTS {p}users (
                ID BIGSERIAL PRIMARY KEY,
                user_login TEXT UNIQUE NOT NULL,
                user_pass TEXT NOT NULL,
                user_nicename TEXT NOT NULL DEFAULT '',
                user_email TEXT NOT NULL DEFAULT '',
                user_url TEXT NOT NULL DEFAULT '',
                user_registered TEXT NOT NULL DEFAULT '',
                user_activation_key TEXT NOT NULL DEFAULT '',
                user_status INTEGER NOT NULL DEFAULT 0,
                display_name TEXT NOT NULL DEFAULT '',
                user_role TEXT NOT NULL DEFAULT 'subscriber',
                avatar_url TEXT NOT NULL DEFAULT ''
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}usermeta (
                umeta_id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                meta_key TEXT NOT NULL DEFAULT '',
                meta_value TEXT NOT NULL DEFAULT ''
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}options (
                option_id BIGSERIAL PRIMARY KEY,
                option_name TEXT UNIQUE NOT NULL,
                option_value TEXT NOT NULL DEFAULT '',
                autoload TEXT NOT NULL DEFAULT 'yes'
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}posts (
                ID BIGSERIAL PRIMARY KEY,
                post_author BIGINT NOT NULL DEFAULT 1,
                post_date TEXT NOT NULL DEFAULT '',
                post_date_gmt TEXT NOT NULL DEFAULT '',
                post_content TEXT NOT NULL DEFAULT '',
                post_title TEXT NOT NULL DEFAULT '',
                post_excerpt TEXT NOT NULL DEFAULT '',
                post_status TEXT NOT NULL DEFAULT 'publish',
                comment_status TEXT NOT NULL DEFAULT 'open',
                ping_status TEXT NOT NULL DEFAULT 'open',
                post_password TEXT NOT NULL DEFAULT '',
                post_name TEXT NOT NULL DEFAULT '',
                to_ping TEXT NOT NULL DEFAULT '',
                pinged TEXT NOT NULL DEFAULT '',
                post_modified TEXT NOT NULL DEFAULT '',
                post_modified_gmt TEXT NOT NULL DEFAULT '',
                post_content_filtered TEXT NOT NULL DEFAULT '',
                post_parent BIGINT NOT NULL DEFAULT 0,
                guid TEXT NOT NULL DEFAULT '',
                menu_order INTEGER NOT NULL DEFAULT 0,
                post_type TEXT NOT NULL DEFAULT 'post',
                post_mime_type TEXT NOT NULL DEFAULT '',
                comment_count INTEGER NOT NULL DEFAULT 0
            )""",
            f"CREATE INDEX IF NOT EXISTS idx_{p}posts_type_status ON {p}posts(post_type, post_status)",
            f"CREATE INDEX IF NOT EXISTS idx_{p}posts_name ON {p}posts(post_name)",
            f"""CREATE TABLE IF NOT EXISTS {p}postmeta (
                meta_id BIGSERIAL PRIMARY KEY,
                post_id BIGINT NOT NULL,
                meta_key TEXT NOT NULL DEFAULT '',
                meta_value TEXT NOT NULL DEFAULT ''
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}comments (
                comment_ID BIGSERIAL PRIMARY KEY,
                comment_post_ID BIGINT NOT NULL,
                comment_author TEXT NOT NULL DEFAULT '',
                comment_author_email TEXT NOT NULL DEFAULT '',
                comment_author_url TEXT NOT NULL DEFAULT '',
                comment_author_IP TEXT NOT NULL DEFAULT '127.0.0.1',
                comment_date TEXT NOT NULL DEFAULT '',
                comment_date_gmt TEXT NOT NULL DEFAULT '',
                comment_content TEXT NOT NULL DEFAULT '',
                comment_karma INTEGER NOT NULL DEFAULT 0,
                comment_approved TEXT NOT NULL DEFAULT '1',
                comment_agent TEXT NOT NULL DEFAULT '',
                comment_type TEXT NOT NULL DEFAULT 'comment',
                comment_parent BIGINT NOT NULL DEFAULT 0,
                user_id BIGINT NOT NULL DEFAULT 0
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}commentmeta (
                meta_id BIGSERIAL PRIMARY KEY,
                comment_id BIGINT NOT NULL,
                meta_key TEXT NOT NULL DEFAULT '',
                meta_value TEXT NOT NULL DEFAULT ''
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}terms (
                term_id BIGSERIAL PRIMARY KEY,
                name TEXT NOT NULL DEFAULT '',
                slug TEXT UNIQUE NOT NULL,
                term_group INTEGER NOT NULL DEFAULT 0
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}term_taxonomy (
                term_taxonomy_id BIGSERIAL PRIMARY KEY,
                term_id BIGINT NOT NULL,
                taxonomy TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                parent BIGINT NOT NULL DEFAULT 0,
                count INTEGER NOT NULL DEFAULT 0
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}term_relationships (
                object_id BIGINT NOT NULL,
                term_taxonomy_id BIGINT NOT NULL,
                term_order INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (object_id, term_taxonomy_id)
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}termmeta (
                meta_id BIGSERIAL PRIMARY KEY,
                term_id BIGINT NOT NULL,
                meta_key TEXT NOT NULL DEFAULT '',
                meta_value TEXT NOT NULL DEFAULT ''
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}links (
                link_id BIGSERIAL PRIMARY KEY,
                link_url TEXT NOT NULL DEFAULT '',
                link_name TEXT NOT NULL DEFAULT '',
                link_image TEXT NOT NULL DEFAULT '',
                link_target TEXT NOT NULL DEFAULT '_blank',
                link_description TEXT NOT NULL DEFAULT '',
                link_visible TEXT NOT NULL DEFAULT 'Y',
                link_owner BIGINT NOT NULL DEFAULT 1,
                link_rating INTEGER NOT NULL DEFAULT 0,
                link_updated TEXT NOT NULL DEFAULT '',
                link_rel TEXT NOT NULL DEFAULT '',
                link_notes TEXT NOT NULL DEFAULT '',
                link_rss TEXT NOT NULL DEFAULT ''
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}app_passwords (
                uuid TEXT PRIMARY KEY,
                user_id BIGINT NOT NULL,
                name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_used TEXT NOT NULL DEFAULT ''
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}sessions (
                session_id TEXT PRIMARY KEY,
                user_id BIGINT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}app_collections (
                id BIGSERIAL PRIMARY KEY,
                slug TEXT UNIQUE NOT NULL,
                label TEXT NOT NULL,
                schema_json TEXT NOT NULL DEFAULT '[]',
                public_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}app_records (
                id BIGSERIAL PRIMARY KEY,
                collection_slug TEXT NOT NULL,
                data_json TEXT NOT NULL DEFAULT '{{}}',
                owner_id BIGINT NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )""",
            f"CREATE INDEX IF NOT EXISTS idx_{p}app_records_col ON {p}app_records(collection_slug)",
            f"""CREATE TABLE IF NOT EXISTS {p}app_keys (
                id BIGSERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                key_prefix TEXT NOT NULL,
                key_hash TEXT UNIQUE NOT NULL,
                scopes TEXT NOT NULL DEFAULT 'read,write',
                user_id BIGINT NOT NULL,
                created_at TEXT NOT NULL,
                last_used TEXT NOT NULL DEFAULT ''
            )""",
            f"""CREATE TABLE IF NOT EXISTS {p}app_webhooks (
                id BIGSERIAL PRIMARY KEY,
                event_name TEXT NOT NULL,
                target_url TEXT NOT NULL,
                secret TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )""",
        ]

    if engine == "mssql":
        def _mssql_guard(tbl: str, body: str) -> str:
            return f"IF OBJECT_ID(N'{p}{tbl}', N'U') IS NULL CREATE TABLE [{p}{tbl}] ({body})"
        return [
            _mssql_guard("users", "ID BIGINT IDENTITY(1,1) PRIMARY KEY, user_login NVARCHAR(120) UNIQUE NOT NULL, user_pass NVARCHAR(255) NOT NULL, user_nicename NVARCHAR(100) NOT NULL DEFAULT '', user_email NVARCHAR(191) NOT NULL DEFAULT '', user_url NVARCHAR(255) NOT NULL DEFAULT '', user_registered NVARCHAR(64) NOT NULL DEFAULT '', user_activation_key NVARCHAR(255) NOT NULL DEFAULT '', user_status INT NOT NULL DEFAULT 0, display_name NVARCHAR(255) NOT NULL DEFAULT '', user_role NVARCHAR(64) NOT NULL DEFAULT 'subscriber', avatar_url NVARCHAR(500) NOT NULL DEFAULT ''"),
            _mssql_guard("usermeta", "umeta_id BIGINT IDENTITY(1,1) PRIMARY KEY, user_id BIGINT NOT NULL, meta_key NVARCHAR(255) NOT NULL DEFAULT '', meta_value NVARCHAR(MAX) NOT NULL DEFAULT ''"),
            _mssql_guard("options", "option_id BIGINT IDENTITY(1,1) PRIMARY KEY, option_name NVARCHAR(191) UNIQUE NOT NULL, option_value NVARCHAR(MAX) NOT NULL DEFAULT '', autoload NVARCHAR(20) NOT NULL DEFAULT 'yes'"),
            _mssql_guard("posts", "ID BIGINT IDENTITY(1,1) PRIMARY KEY, post_author BIGINT NOT NULL DEFAULT 1, post_date NVARCHAR(64) NOT NULL DEFAULT '', post_date_gmt NVARCHAR(64) NOT NULL DEFAULT '', post_content NVARCHAR(MAX) NOT NULL DEFAULT '', post_title NVARCHAR(MAX) NOT NULL DEFAULT '', post_excerpt NVARCHAR(MAX) NOT NULL DEFAULT '', post_status NVARCHAR(32) NOT NULL DEFAULT 'publish', comment_status NVARCHAR(32) NOT NULL DEFAULT 'open', ping_status NVARCHAR(32) NOT NULL DEFAULT 'open', post_password NVARCHAR(255) NOT NULL DEFAULT '', post_name NVARCHAR(255) NOT NULL DEFAULT '', to_ping NVARCHAR(MAX) NOT NULL DEFAULT '', pinged NVARCHAR(MAX) NOT NULL DEFAULT '', post_modified NVARCHAR(64) NOT NULL DEFAULT '', post_modified_gmt NVARCHAR(64) NOT NULL DEFAULT '', post_content_filtered NVARCHAR(MAX) NOT NULL DEFAULT '', post_parent BIGINT NOT NULL DEFAULT 0, guid NVARCHAR(500) NOT NULL DEFAULT '', menu_order INT NOT NULL DEFAULT 0, post_type NVARCHAR(32) NOT NULL DEFAULT 'post', post_mime_type NVARCHAR(100) NOT NULL DEFAULT '', comment_count INT NOT NULL DEFAULT 0"),
            _mssql_guard("postmeta", "meta_id BIGINT IDENTITY(1,1) PRIMARY KEY, post_id BIGINT NOT NULL, meta_key NVARCHAR(255) NOT NULL DEFAULT '', meta_value NVARCHAR(MAX) NOT NULL DEFAULT ''"),
            _mssql_guard("comments", "comment_ID BIGINT IDENTITY(1,1) PRIMARY KEY, comment_post_ID BIGINT NOT NULL, comment_author NVARCHAR(255) NOT NULL DEFAULT '', comment_author_email NVARCHAR(191) NOT NULL DEFAULT '', comment_author_url NVARCHAR(255) NOT NULL DEFAULT '', comment_author_IP NVARCHAR(100) NOT NULL DEFAULT '127.0.0.1', comment_date NVARCHAR(64) NOT NULL DEFAULT '', comment_date_gmt NVARCHAR(64) NOT NULL DEFAULT '', comment_content NVARCHAR(MAX) NOT NULL DEFAULT '', comment_karma INT NOT NULL DEFAULT 0, comment_approved NVARCHAR(20) NOT NULL DEFAULT '1', comment_agent NVARCHAR(255) NOT NULL DEFAULT '', comment_type NVARCHAR(32) NOT NULL DEFAULT 'comment', comment_parent BIGINT NOT NULL DEFAULT 0, user_id BIGINT NOT NULL DEFAULT 0"),
            _mssql_guard("commentmeta", "meta_id BIGINT IDENTITY(1,1) PRIMARY KEY, comment_id BIGINT NOT NULL, meta_key NVARCHAR(255) NOT NULL DEFAULT '', meta_value NVARCHAR(MAX) NOT NULL DEFAULT ''"),
            _mssql_guard("terms", "term_id BIGINT IDENTITY(1,1) PRIMARY KEY, name NVARCHAR(255) NOT NULL DEFAULT '', slug NVARCHAR(191) UNIQUE NOT NULL, term_group INT NOT NULL DEFAULT 0"),
            _mssql_guard("term_taxonomy", "term_taxonomy_id BIGINT IDENTITY(1,1) PRIMARY KEY, term_id BIGINT NOT NULL, taxonomy NVARCHAR(64) NOT NULL DEFAULT '', description NVARCHAR(MAX) NOT NULL DEFAULT '', parent BIGINT NOT NULL DEFAULT 0, count INT NOT NULL DEFAULT 0"),
            _mssql_guard("term_relationships", "object_id BIGINT NOT NULL, term_taxonomy_id BIGINT NOT NULL, term_order INT NOT NULL DEFAULT 0, PRIMARY KEY (object_id, term_taxonomy_id)"),
            _mssql_guard("termmeta", "meta_id BIGINT IDENTITY(1,1) PRIMARY KEY, term_id BIGINT NOT NULL, meta_key NVARCHAR(255) NOT NULL DEFAULT '', meta_value NVARCHAR(MAX) NOT NULL DEFAULT ''"),
            _mssql_guard("links", "link_id BIGINT IDENTITY(1,1) PRIMARY KEY, link_url NVARCHAR(500) NOT NULL DEFAULT '', link_name NVARCHAR(255) NOT NULL DEFAULT '', link_image NVARCHAR(500) NOT NULL DEFAULT '', link_target NVARCHAR(32) NOT NULL DEFAULT '_blank', link_description NVARCHAR(500) NOT NULL DEFAULT '', link_visible NVARCHAR(20) NOT NULL DEFAULT 'Y', link_owner BIGINT NOT NULL DEFAULT 1, link_rating INT NOT NULL DEFAULT 0, link_updated NVARCHAR(64) NOT NULL DEFAULT '', link_rel NVARCHAR(255) NOT NULL DEFAULT '', link_notes NVARCHAR(MAX) NOT NULL DEFAULT '', link_rss NVARCHAR(500) NOT NULL DEFAULT ''"),
            _mssql_guard("app_passwords", "uuid NVARCHAR(64) PRIMARY KEY, user_id BIGINT NOT NULL, name NVARCHAR(255) NOT NULL, password_hash NVARCHAR(255) NOT NULL, created_at NVARCHAR(64) NOT NULL, last_used NVARCHAR(64) NOT NULL DEFAULT ''"),
            _mssql_guard("sessions", "session_id NVARCHAR(128) PRIMARY KEY, user_id BIGINT NOT NULL, created_at NVARCHAR(64) NOT NULL, expires_at NVARCHAR(64) NOT NULL"),
            _mssql_guard("app_collections", "id BIGINT IDENTITY(1,1) PRIMARY KEY, slug NVARCHAR(191) UNIQUE NOT NULL, label NVARCHAR(255) NOT NULL, schema_json NVARCHAR(MAX) NOT NULL DEFAULT '[]', public_read INT NOT NULL DEFAULT 0, created_at NVARCHAR(64) NOT NULL"),
            _mssql_guard("app_records", "id BIGINT IDENTITY(1,1) PRIMARY KEY, collection_slug NVARCHAR(191) NOT NULL, data_json NVARCHAR(MAX) NOT NULL DEFAULT '{}', owner_id BIGINT NOT NULL DEFAULT 0, created_at NVARCHAR(64) NOT NULL, updated_at NVARCHAR(64) NOT NULL"),
            _mssql_guard("app_keys", "id BIGINT IDENTITY(1,1) PRIMARY KEY, name NVARCHAR(255) NOT NULL, key_prefix NVARCHAR(64) NOT NULL, key_hash NVARCHAR(191) UNIQUE NOT NULL, scopes NVARCHAR(255) NOT NULL DEFAULT 'read,write', user_id BIGINT NOT NULL, created_at NVARCHAR(64) NOT NULL, last_used NVARCHAR(64) NOT NULL DEFAULT ''"),
            _mssql_guard("app_webhooks", "id BIGINT IDENTITY(1,1) PRIMARY KEY, event_name NVARCHAR(191) NOT NULL, target_url NVARCHAR(500) NOT NULL, secret NVARCHAR(255) NOT NULL DEFAULT '', active INT NOT NULL DEFAULT 1, created_at NVARCHAR(64) NOT NULL"),
        ]

    if engine == "oracle":
        def _ora_block(tbl: str, cols: str) -> str:
            return (
                f"BEGIN EXECUTE IMMEDIATE 'CREATE TABLE {p}{tbl} ({cols})'; "
                "EXCEPTION WHEN OTHERS THEN IF SQLCODE != -955 THEN RAISE; END IF; END;"
            )
        return [
            _ora_block("users", "ID NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, user_login VARCHAR2(120) UNIQUE NOT NULL, user_pass VARCHAR2(255) NOT NULL, user_nicename VARCHAR2(100) DEFAULT '', user_email VARCHAR2(191) DEFAULT '', user_url VARCHAR2(255) DEFAULT '', user_registered VARCHAR2(64) DEFAULT '', user_activation_key VARCHAR2(255) DEFAULT '', user_status NUMBER DEFAULT 0, display_name VARCHAR2(255) DEFAULT '', user_role VARCHAR2(64) DEFAULT 'subscriber', avatar_url VARCHAR2(500) DEFAULT ''"),
            _ora_block("usermeta", "umeta_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, user_id NUMBER NOT NULL, meta_key VARCHAR2(255) DEFAULT '', meta_value CLOB DEFAULT ''"),
            _ora_block("options", "option_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, option_name VARCHAR2(191) UNIQUE NOT NULL, option_value CLOB DEFAULT '', autoload VARCHAR2(20) DEFAULT 'yes'"),
            _ora_block("posts", "ID NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, post_author NUMBER DEFAULT 1, post_date VARCHAR2(64) DEFAULT '', post_date_gmt VARCHAR2(64) DEFAULT '', post_content CLOB DEFAULT '', post_title CLOB DEFAULT '', post_excerpt CLOB DEFAULT '', post_status VARCHAR2(32) DEFAULT 'publish', comment_status VARCHAR2(32) DEFAULT 'open', ping_status VARCHAR2(32) DEFAULT 'open', post_password VARCHAR2(255) DEFAULT '', post_name VARCHAR2(255) DEFAULT '', to_ping CLOB DEFAULT '', pinged CLOB DEFAULT '', post_modified VARCHAR2(64) DEFAULT '', post_modified_gmt VARCHAR2(64) DEFAULT '', post_content_filtered CLOB DEFAULT '', post_parent NUMBER DEFAULT 0, guid VARCHAR2(500) DEFAULT '', menu_order NUMBER DEFAULT 0, post_type VARCHAR2(32) DEFAULT 'post', post_mime_type VARCHAR2(100) DEFAULT '', comment_count NUMBER DEFAULT 0"),
            _ora_block("postmeta", "meta_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, post_id NUMBER NOT NULL, meta_key VARCHAR2(255) DEFAULT '', meta_value CLOB DEFAULT ''"),
            _ora_block("comments", "comment_ID NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, comment_post_ID NUMBER NOT NULL, comment_author VARCHAR2(255) DEFAULT '', comment_author_email VARCHAR2(191) DEFAULT '', comment_author_url VARCHAR2(255) DEFAULT '', comment_author_IP VARCHAR2(100) DEFAULT '127.0.0.1', comment_date VARCHAR2(64) DEFAULT '', comment_date_gmt VARCHAR2(64) DEFAULT '', comment_content CLOB DEFAULT '', comment_karma NUMBER DEFAULT 0, comment_approved VARCHAR2(20) DEFAULT '1', comment_agent VARCHAR2(255) DEFAULT '', comment_type VARCHAR2(32) DEFAULT 'comment', comment_parent NUMBER DEFAULT 0, user_id NUMBER DEFAULT 0"),
            _ora_block("commentmeta", "meta_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, comment_id NUMBER NOT NULL, meta_key VARCHAR2(255) DEFAULT '', meta_value CLOB DEFAULT ''"),
            _ora_block("terms", "term_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, name VARCHAR2(255) DEFAULT '', slug VARCHAR2(191) UNIQUE NOT NULL, term_group NUMBER DEFAULT 0"),
            _ora_block("term_taxonomy", "term_taxonomy_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, term_id NUMBER NOT NULL, taxonomy VARCHAR2(64) DEFAULT '', description CLOB DEFAULT '', parent NUMBER DEFAULT 0, count NUMBER DEFAULT 0"),
            _ora_block("term_relationships", "object_id NUMBER NOT NULL, term_taxonomy_id NUMBER NOT NULL, term_order NUMBER DEFAULT 0, PRIMARY KEY (object_id, term_taxonomy_id)"),
            _ora_block("termmeta", "meta_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, term_id NUMBER NOT NULL, meta_key VARCHAR2(255) DEFAULT '', meta_value CLOB DEFAULT ''"),
            _ora_block("links", "link_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, link_url VARCHAR2(500) DEFAULT '', link_name VARCHAR2(255) DEFAULT '', link_image VARCHAR2(500) DEFAULT '', link_target VARCHAR2(32) DEFAULT '_blank', link_description VARCHAR2(500) DEFAULT '', link_visible VARCHAR2(20) DEFAULT 'Y', link_owner NUMBER DEFAULT 1, link_rating NUMBER DEFAULT 0, link_updated VARCHAR2(64) DEFAULT '', link_rel VARCHAR2(255) DEFAULT '', link_notes CLOB DEFAULT '', link_rss VARCHAR2(500) DEFAULT ''"),
            _ora_block("app_passwords", "uuid VARCHAR2(64) PRIMARY KEY, user_id NUMBER NOT NULL, name VARCHAR2(255) NOT NULL, password_hash VARCHAR2(255) NOT NULL, created_at VARCHAR2(64) NOT NULL, last_used VARCHAR2(64) DEFAULT ''"),
            _ora_block("sessions", "session_id VARCHAR2(128) PRIMARY KEY, user_id NUMBER NOT NULL, created_at VARCHAR2(64) NOT NULL, expires_at VARCHAR2(64) NOT NULL"),
            _ora_block("app_collections", "id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, slug VARCHAR2(191) UNIQUE NOT NULL, label VARCHAR2(255) NOT NULL, schema_json CLOB DEFAULT '[]', public_read NUMBER DEFAULT 0, created_at VARCHAR2(64) NOT NULL"),
            _ora_block("app_records", "id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, collection_slug VARCHAR2(191) NOT NULL, data_json CLOB DEFAULT '{}', owner_id NUMBER DEFAULT 0, created_at VARCHAR2(64) NOT NULL, updated_at VARCHAR2(64) NOT NULL"),
            _ora_block("app_keys", "id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, name VARCHAR2(255) NOT NULL, key_prefix VARCHAR2(64) NOT NULL, key_hash VARCHAR2(191) UNIQUE NOT NULL, scopes VARCHAR2(255) DEFAULT 'read,write', user_id NUMBER NOT NULL, created_at VARCHAR2(64) NOT NULL, last_used VARCHAR2(64) DEFAULT ''"),
            _ora_block("app_webhooks", "id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, event_name VARCHAR2(191) NOT NULL, target_url VARCHAR2(500) NOT NULL, secret VARCHAR2(255) DEFAULT '', active NUMBER DEFAULT 1, created_at VARCHAR2(64) NOT NULL"),
        ]

    # Default: SQLite with 100% WordPress 12-table parity + Enterprise tables
    return [
        f"""CREATE TABLE IF NOT EXISTS {p}users (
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
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}usermeta (
            umeta_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            meta_key TEXT NOT NULL,
            meta_value TEXT DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES {p}users(ID) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}options (
            option_id INTEGER PRIMARY KEY AUTOINCREMENT,
            option_name TEXT UNIQUE NOT NULL,
            option_value TEXT DEFAULT '',
            autoload TEXT DEFAULT 'yes'
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}posts (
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
            to_ping TEXT DEFAULT '',
            pinged TEXT DEFAULT '',
            post_modified TEXT NOT NULL,
            post_modified_gmt TEXT NOT NULL,
            post_content_filtered TEXT DEFAULT '',
            post_parent INTEGER DEFAULT 0,
            guid TEXT DEFAULT '',
            menu_order INTEGER DEFAULT 0,
            post_type TEXT DEFAULT 'post',
            post_mime_type TEXT DEFAULT '',
            comment_count INTEGER DEFAULT 0
        )""",
        f"CREATE INDEX IF NOT EXISTS idx_{p}posts_type_status ON {p}posts(post_type, post_status)",
        f"CREATE INDEX IF NOT EXISTS idx_{p}posts_name ON {p}posts(post_name)",
        f"""CREATE TABLE IF NOT EXISTS {p}postmeta (
            meta_id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            meta_key TEXT NOT NULL,
            meta_value TEXT DEFAULT '',
            FOREIGN KEY (post_id) REFERENCES {p}posts(ID) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}comments (
            comment_ID INTEGER PRIMARY KEY AUTOINCREMENT,
            comment_post_ID INTEGER NOT NULL,
            comment_author TEXT NOT NULL,
            comment_author_email TEXT DEFAULT '',
            comment_author_url TEXT DEFAULT '',
            comment_author_IP TEXT DEFAULT '127.0.0.1',
            comment_date TEXT NOT NULL,
            comment_date_gmt TEXT DEFAULT '',
            comment_content TEXT NOT NULL,
            comment_karma INTEGER DEFAULT 0,
            comment_approved TEXT DEFAULT '1',
            comment_agent TEXT DEFAULT '',
            comment_type TEXT DEFAULT 'comment',
            comment_parent INTEGER DEFAULT 0,
            user_id INTEGER DEFAULT 0,
            FOREIGN KEY (comment_post_ID) REFERENCES {p}posts(ID) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}commentmeta (
            meta_id INTEGER PRIMARY KEY AUTOINCREMENT,
            comment_id INTEGER NOT NULL,
            meta_key TEXT NOT NULL,
            meta_value TEXT DEFAULT '',
            FOREIGN KEY (comment_id) REFERENCES {p}comments(comment_ID) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}terms (
            term_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            term_group INTEGER DEFAULT 0
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}term_taxonomy (
            term_taxonomy_id INTEGER PRIMARY KEY AUTOINCREMENT,
            term_id INTEGER NOT NULL,
            taxonomy TEXT NOT NULL,
            description TEXT DEFAULT '',
            parent INTEGER DEFAULT 0,
            count INTEGER DEFAULT 0,
            FOREIGN KEY (term_id) REFERENCES {p}terms(term_id) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}term_relationships (
            object_id INTEGER NOT NULL,
            term_taxonomy_id INTEGER NOT NULL,
            term_order INTEGER DEFAULT 0,
            PRIMARY KEY (object_id, term_taxonomy_id),
            FOREIGN KEY (object_id) REFERENCES {p}posts(ID) ON DELETE CASCADE,
            FOREIGN KEY (term_taxonomy_id) REFERENCES {p}term_taxonomy(term_taxonomy_id) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}termmeta (
            meta_id INTEGER PRIMARY KEY AUTOINCREMENT,
            term_id INTEGER NOT NULL,
            meta_key TEXT NOT NULL,
            meta_value TEXT DEFAULT '',
            FOREIGN KEY (term_id) REFERENCES {p}terms(term_id) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}links (
            link_id INTEGER PRIMARY KEY AUTOINCREMENT,
            link_url TEXT NOT NULL,
            link_name TEXT NOT NULL,
            link_image TEXT DEFAULT '',
            link_target TEXT DEFAULT '_blank',
            link_description TEXT DEFAULT '',
            link_visible TEXT DEFAULT 'Y',
            link_owner INTEGER DEFAULT 1,
            link_rating INTEGER DEFAULT 0,
            link_updated TEXT NOT NULL,
            link_rel TEXT DEFAULT '',
            link_notes TEXT DEFAULT '',
            link_rss TEXT DEFAULT ''
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}app_passwords (
            uuid TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL,
            last_used TEXT DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES {p}users(ID) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}sessions (
            session_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES {p}users(ID) ON DELETE CASCADE
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}app_collections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT UNIQUE NOT NULL,
            label TEXT NOT NULL,
            schema_json TEXT DEFAULT '[]',
            public_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}app_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collection_slug TEXT NOT NULL,
            data_json TEXT NOT NULL DEFAULT '{{}}',
            owner_id INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""",
        f"CREATE INDEX IF NOT EXISTS idx_{p}app_records_col ON {p}app_records(collection_slug)",
        f"""CREATE TABLE IF NOT EXISTS {p}app_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            key_prefix TEXT NOT NULL,
            key_hash TEXT UNIQUE NOT NULL,
            scopes TEXT DEFAULT 'read,write',
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            last_used TEXT DEFAULT ''
        )""",
        f"""CREATE TABLE IF NOT EXISTS {p}app_webhooks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_name TEXT NOT NULL,
            target_url TEXT NOT NULL,
            secret TEXT DEFAULT '',
            active INTEGER DEFAULT 1,
            created_at TEXT NOT NULL
        )""",
    ]
