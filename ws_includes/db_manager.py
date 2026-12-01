"""
Workshop Full Database Management, WordPress Parity Audit, SQL Export/Import & Live Migration
(`ws_includes/db_manager.py`).
"""

import re
import sqlite3
from pathlib import Path
from typing import Any

import ws_config
from ws_includes.db import get_connection, init_schema, wsdb
from ws_includes.db_dialects import (
    SUPPORTED_DATABASES,
    WP_CORE_TABLES,
    adapt_sql_and_params,
    get_schema_statements,
    normalize_row,
    open_network_connection,
    validate_prefix,
)

ALL_MANAGED_TABLES = list(WP_CORE_TABLES.keys()) + [
    "app_passwords",
    "sessions",
    "app_collections",
    "app_records",
    "app_keys",
    "app_webhooks",
]


def _quote_ident(ident: str, engine: str) -> str:
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", ident or ""):
        raise ValueError(f"Unsafe SQL identifier: {ident}")
    if engine in ("mysql", "mariadb"):
        return f"`{ident}`"
    if engine == "mssql":
        return f"[{ident}]"
    return ident


def _split_sql_statements(sql_text: str) -> list[str]:
    """Split SQL script cleanly by semicolons outside string literals and comments."""
    stmts: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    in_backtick = False
    i = 0
    n = len(sql_text)
    while i < n:
        ch = sql_text[i]
        nxt = sql_text[i + 1] if i + 1 < n else ""
        if not in_single and not in_double and not in_backtick:
            if ch == "-" and nxt == "-":
                nl = sql_text.find("\n", i)
                i = n if nl == -1 else nl + 1
                continue
            if ch == "#":
                nl = sql_text.find("\n", i)
                i = n if nl == -1 else nl + 1
                continue
            if ch == "/" and nxt == "*":
                end_c = sql_text.find("*/", i + 2)
                i = n if end_c == -1 else end_c + 2
                continue
        if ch == "'" and not in_double and not in_backtick:
            if in_single and nxt == "'":
                buf.append("''")
                i += 2
                continue
            if in_single and i > 0 and sql_text[i - 1] == "\\":
                buf.append(ch)
                i += 1
                continue
            in_single = not in_single
        elif ch == '"' and not in_single and not in_backtick:
            in_double = not in_double
        elif ch == "`" and not in_single and not in_double:
            in_backtick = not in_backtick
        elif ch == ";" and not in_single and not in_double and not in_backtick:
            s = "".join(buf).strip()
            if s:
                stmts.append(s)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def _list_raw_tables() -> list[str]:
    engine = ws_config.WS_DB_ENGINE
    if engine == "sqlite":
        rows = wsdb.query(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        return [str(r["name"]) for r in rows]
    if engine in ("mysql", "mariadb"):
        rows = wsdb.query(
            "SELECT TABLE_NAME AS name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY TABLE_NAME"
        )
        return [str(r.get("name") or next(iter(r.values()))) for r in rows]
    if engine == "postgresql":
        rows = wsdb.query(
            "SELECT tablename AS name FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
        )
        return [str(r.get("name") or next(iter(r.values()))) for r in rows]
    if engine == "mssql":
        rows = wsdb.query(
            "SELECT TABLE_NAME AS name FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME"
        )
        return [str(r.get("name") or next(iter(r.values()))) for r in rows]
    if engine == "oracle":
        rows = wsdb.query("SELECT table_name AS name FROM user_tables ORDER BY table_name")
        return [str(r.get("name") or next(iter(r.values()))).lower() for r in rows]
    return []


def get_table_columns(table: str) -> list[dict[str, Any]]:
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Unknown table: {table}")
    engine = ws_config.WS_DB_ENGINE
    q_tbl = _quote_ident(table, engine)

    if engine == "sqlite":
        rows = wsdb.query(f"PRAGMA table_info({q_tbl})")
        return [
            {
                "name": str(r["name"]),
                "type": str(r.get("type") or "TEXT"),
                "pk": bool(r.get("pk")),
                "notnull": bool(r.get("notnull")),
            }
            for r in rows
        ]
    if engine in ("mysql", "mariadb"):
        rows = wsdb.query(f"SHOW COLUMNS FROM {q_tbl}")
        return [
            {
                "name": str(r.get("Field") or ""),
                "type": str(r.get("Type") or ""),
                "pk": str(r.get("Key") or "") == "PRI",
                "notnull": str(r.get("Null") or "") == "NO",
            }
            for r in rows
        ]
    if engine == "postgresql":
        rows = wsdb.query(
            """
            SELECT column_name AS name, data_type AS dtype, is_nullable
            FROM information_schema.columns
            WHERE table_schema = 'public' AND LOWER(table_name) = LOWER(?)
            ORDER BY ordinal_position
            """,
            (table,),
        )
        pk_rows = wsdb.query(
            """
            SELECT a.attname AS col
            FROM pg_index i
            JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
            WHERE i.indrelid = ?::regclass AND i.indisprimary
            """,
            (table,),
        )
        pks = {str(r["col"]).lower() for r in pk_rows}
        out = []
        for r in rows:
            canon = normalize_row({str(r["name"]): 1})
            cname = next(iter(canon.keys()))
            out.append(
                {
                    "name": cname,
                    "type": str(r.get("dtype") or "text"),
                    "pk": cname.lower() in pks,
                    "notnull": str(r.get("is_nullable") or "") == "NO",
                }
            )
        return out
    if engine == "mssql":
        rows = wsdb.query(
            """
            SELECT COLUMN_NAME AS name, DATA_TYPE AS dtype, IS_NULLABLE AS is_nullable
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = ?
            ORDER BY ORDINAL_POSITION
            """,
            (table,),
        )
        return [
            {
                "name": str(r["name"]),
                "type": str(r.get("dtype") or ""),
                "pk": False,
                "notnull": str(r.get("is_nullable") or "") == "NO",
            }
            for r in rows
        ]
    if engine == "oracle":
        rows = wsdb.query(
            "SELECT column_name AS name, data_type AS dtype, nullable FROM user_tab_columns WHERE LOWER(table_name) = LOWER(?) ORDER BY column_id",
            (table,),
        )
        out = []
        for r in rows:
            canon = normalize_row({str(r["name"]): 1})
            cname = next(iter(canon.keys()))
            out.append(
                {
                    "name": cname,
                    "type": str(r.get("dtype") or ""),
                    "pk": False,
                    "notnull": str(r.get("nullable") or "") == "N",
                }
            )
        return out
    return []


def list_tables_with_counts() -> list[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    engine = ws_config.WS_DB_ENGINE
    raw_tables = _list_raw_tables()
    wp_set = {f"{p}{t}".lower() for t in WP_CORE_TABLES}
    ent_set = {f"{p}{t}".lower() for t in ("app_passwords", "sessions", "app_collections", "app_records", "app_keys", "app_webhooks")}

    result: list[dict[str, Any]] = []
    for tbl in raw_tables:
        q_tbl = _quote_ident(tbl, engine)
        try:
            cnt = int(wsdb.get_var(f"SELECT COUNT(*) FROM {q_tbl}") or 0)
        except Exception:
            cnt = 0
        try:
            cols = get_table_columns(tbl)
        except Exception:
            cols = []
        low = tbl.lower()
        if low in wp_set:
            group = "WordPress Core"
        elif low in ent_set:
            group = "Workshop Enterprise"
        else:
            group = "Custom"
        result.append(
            {
                "name": tbl,
                "rows": cnt,
                "columns": len(cols),
                "group": group,
                "pk": next((c["name"] for c in cols if c["pk"]), cols[0]["name"] if cols else "id"),
            }
        )
    return result


def audit_wordpress_parity() -> dict[str, Any]:
    """Compare active database schema column-for-column against WordPress 6.x core tables."""
    p = ws_config.WS_TABLE_PREFIX
    raw_tables_map = {t.lower(): t for t in _list_raw_tables()}
    details: list[dict[str, Any]] = []
    matched_tables = 0
    total_wp_cols = 0
    matched_wp_cols = 0

    for wp_base, expected_cols in WP_CORE_TABLES.items():
        full_name = f"{p}{wp_base}"
        actual_tbl = raw_tables_map.get(full_name.lower())
        total_wp_cols += len(expected_cols)
        if not actual_tbl:
            details.append(
                {
                    "wp_table": f"wp_{wp_base}",
                    "active_table": full_name,
                    "exists": False,
                    "missing_columns": list(expected_cols),
                    "matched_cols": 0,
                    "total_cols": len(expected_cols),
                }
            )
            continue

        cols_meta = get_table_columns(actual_tbl)
        actual_cols_lower = {c["name"].lower() for c in cols_meta}
        missing = [c for c in expected_cols if c.lower() not in actual_cols_lower]
        matched = len(expected_cols) - len(missing)
        matched_wp_cols += matched
        if not missing:
            matched_tables += 1
        details.append(
            {
                "wp_table": f"wp_{wp_base}",
                "active_table": actual_tbl,
                "exists": True,
                "missing_columns": missing,
                "matched_cols": matched,
                "total_cols": len(expected_cols),
            }
        )

    pct = round((matched_wp_cols / max(1, total_wp_cols)) * 100.0, 1)
    return {
        "engine": ws_config.WS_DB_ENGINE,
        "engine_label": SUPPORTED_DATABASES.get(ws_config.WS_DB_ENGINE, {}).get("label", ws_config.WS_DB_ENGINE),
        "prefix": p,
        "matched_tables": matched_tables,
        "total_tables": len(WP_CORE_TABLES),
        "matched_columns": matched_wp_cols,
        "total_columns": total_wp_cols,
        "parity_percent": pct,
        "details": details,
    }


def browse_table(table: str, limit: int = 25, offset: int = 0, search: str = "") -> dict[str, Any]:
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Table '{table}' not found.")
    engine = ws_config.WS_DB_ENGINE
    q_tbl = _quote_ident(table, engine)
    cols = get_table_columns(table)
    col_names = [c["name"] for c in cols]
    pk_col = next((c["name"] for c in cols if c["pk"]), col_names[0] if col_names else "")

    where_sql = ""
    params: list[Any] = []
    if search.strip() and col_names:
        like_pat = f"%{search.strip()}%"
        like_clauses = []
        for cn in col_names[:8]:
            q_cn = _quote_ident(cn, engine)
            if engine == "postgresql":
                like_clauses.append(f"CAST({q_cn} AS TEXT) LIKE ?")
            elif engine == "mssql":
                like_clauses.append(f"CAST({q_cn} AS NVARCHAR(MAX)) LIKE ?")
            else:
                like_clauses.append(f"{q_cn} LIKE ?")
            params.append(like_pat)
        where_sql = " WHERE (" + " OR ".join(like_clauses) + ")"

    total = int(wsdb.get_var(f"SELECT COUNT(*) FROM {q_tbl}{where_sql}", tuple(params)) or 0)
    order_clause = f" ORDER BY {_quote_ident(pk_col, engine)} DESC" if pk_col else ""
    q_params = tuple(params) + (int(limit), int(offset))
    rows = wsdb.query(f"SELECT * FROM {q_tbl}{where_sql}{order_clause} LIMIT ? OFFSET ?", q_params)
    return {
        "table": table,
        "columns": cols,
        "pk": pk_col,
        "rows": rows,
        "total": total,
    }


def insert_table_row(table: str, values: dict[str, str]) -> int:
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Unknown table: {table}")
    engine = ws_config.WS_DB_ENGINE
    q_tbl = _quote_ident(table, engine)
    cols = get_table_columns(table)
    allowed = {c["name"] for c in cols}
    pk_auto = next((c["name"] for c in cols if c["pk"]), "")

    insert_cols: list[str] = []
    insert_vals: list[Any] = []
    for k, v in values.items():
        if k in allowed and not (k == pk_auto and str(v).strip() == ""):
            insert_cols.append(_quote_ident(k, engine))
            insert_vals.append(v)

    if not insert_cols:
        raise ValueError("Provide at least one column value to insert.")

    placeholders = ", ".join(["?"] * len(insert_cols))
    sql = f"INSERT INTO {q_tbl} ({', '.join(insert_cols)}) VALUES ({placeholders})"
    return wsdb.execute(sql, tuple(insert_vals))


def delete_table_row(table: str, pk_col: str, pk_val: str) -> int:
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Unknown table: {table}")
    cols = get_table_columns(table)
    if pk_col not in {c["name"] for c in cols}:
        raise ValueError(f"Unknown column: {pk_col}")
    engine = ws_config.WS_DB_ENGINE
    q_tbl = _quote_ident(table, engine)
    q_pk = _quote_ident(pk_col, engine)
    return wsdb.update(f"DELETE FROM {q_tbl} WHERE {q_pk} = ?", (pk_val,))


def execute_admin_sql(sql_text: str) -> list[dict[str, Any]]:
    stmts = _split_sql_statements(sql_text)
    results: list[dict[str, Any]] = []
    for stmt in stmts[:25]:
        head = stmt.lstrip().upper()
        if head.startswith(("SELECT", "PRAGMA", "SHOW", "EXPLAIN", "WITH")):
            rows = wsdb.query(stmt)
            cols = list(rows[0].keys()) if rows else []
            results.append({"sql": stmt, "columns": cols, "rows": rows[:200], "affected": len(rows), "is_select": True})
        else:
            affected = wsdb.update(stmt)
            results.append({"sql": stmt, "columns": [], "rows": [], "affected": affected, "is_select": False})
    return results


def _sql_literal(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, (int, float)):
        return str(val)
    s = str(val)
    escaped = s.replace("\\", "\\\\").replace("'", "\\'").replace("\r", "\\r").replace("\n", "\\n")
    return f"'{escaped}'"


def _sql_literal_ansi(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, (int, float)):
        return str(val)
    s = str(val).replace("'", "''")
    return f"'{s}'"


def export_sql_dump(target_dialect: str = "mysql", export_prefix: str | None = None) -> str:
    """Export complete schema + data as an executable .sql dump for any database dialect."""
    dialect = (target_dialect or "mysql").lower().strip()
    active_p = ws_config.WS_TABLE_PREFIX
    out_p = validate_prefix(export_prefix) if export_prefix else active_p

    lines: list[str] = [
        "-- ============================================================",
        "-- Workshop CMS Universal SQL Dump",
        f"-- Target Dialect: {dialect.upper()} (WordPress 6.x Schema Parity)",
        f"-- Source Engine: {ws_config.WS_DB_ENGINE} | Prefix: {out_p}",
        "-- ============================================================",
        "",
    ]
    if dialect in ("mysql", "mariadb"):
        lines.append('SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";')
        lines.append("SET NAMES utf8mb4;")
        lines.append("SET FOREIGN_KEY_CHECKS = 0;")
        lines.append("")

    for ddl in get_schema_statements(dialect, out_p):
        lines.append(ddl.strip() + ";")
        lines.append("")

    raw_tables = _list_raw_tables()
    raw_map = {t.lower(): t for t in raw_tables}

    for base in ALL_MANAGED_TABLES:
        src_tbl = raw_map.get(f"{active_p}{base}".lower())
        if not src_tbl:
            continue
        dst_tbl = f"{out_p}{base}"
        q_src = _quote_ident(src_tbl, ws_config.WS_DB_ENGINE)
        rows = wsdb.query(f"SELECT * FROM {q_src}")
        if not rows:
            continue
        cols = list(rows[0].keys())
        col_list = ", ".join(_quote_ident(c, dialect) for c in cols)
        q_dst = _quote_ident(dst_tbl, dialect)
        lines.append(f"-- Data for table `{dst_tbl}` ({len(rows)} rows)")
        lit_fn = _sql_literal if dialect in ("mysql", "mariadb") else _sql_literal_ansi
        for row in rows:
            vals = ", ".join(lit_fn(row.get(c)) for c in cols)
            lines.append(f"INSERT INTO {q_dst} ({col_list}) VALUES ({vals});")
        lines.append("")

    if dialect in ("mysql", "mariadb"):
        lines.append("SET FOREIGN_KEY_CHECKS = 1;")
    return "\n".join(lines)


def _translate_mysql_string_escapes(stmt: str) -> str:
    """Convert MySQL backslash escapes inside single-quoted literals to ANSI SQL.'' escapes."""
    out: list[str] = []
    in_single = False
    i = 0
    n = len(stmt)
    while i < n:
        ch = stmt[i]
        if ch == "'":
            if not in_single:
                in_single = True
                out.append(ch)
            else:
                if i + 1 < n and stmt[i + 1] == "'":
                    out.append("''")
                    i += 2
                    continue
                in_single = False
                out.append(ch)
            i += 1
            continue
        if in_single and ch == "\\" and i + 1 < n:
            nxt = stmt[i + 1]
            if nxt == "'":
                out.append("''")
            elif nxt == '"':
                out.append('"')
            elif nxt == "n":
                out.append("\n")
            elif nxt == "r":
                out.append("\r")
            elif nxt == "t":
                out.append("\t")
            elif nxt == "\\":
                out.append("\\")
            else:
                out.append(nxt)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _adapt_mysql_create_for_sqlite(stmt: str) -> str:
    """Translate MySQL WordPress CREATE TABLE DDL into clean SQLite DDL."""
    s = stmt.replace("`", "")
    s = re.sub(r"\)\s*ENGINE\s*=.*$", ")", s, flags=re.IGNORECASE | re.DOTALL)
    m_head = re.match(r"^\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([^\s(]+)\s*\((.*)\)\s*$", s, flags=re.IGNORECASE | re.DOTALL)
    if not m_head:
        return s
    tbl_name = m_head.group(1)
    body = m_head.group(2)

    # Split top-level comma-separated clauses
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_sq = False
    for ch in body:
        if ch == "'":
            in_sq = not in_sq
        elif not in_sq:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                parts.append("".join(buf).strip())
                buf = []
                continue
        buf.append(ch)
    if "".join(buf).strip():
        parts.append("".join(buf).strip())

    pk_cols: list[str] = []
    unique_cols: set[str] = set()
    col_defs: list[str] = []
    for part in parts:
        up = part.upper()
        if up.startswith("PRIMARY KEY"):
            m_pk = re.search(r"\(([^)]+)\)", part)
            if m_pk:
                pk_cols = [c.strip().split("(")[0] for c in m_pk.group(1).split(",")]
            continue
        if up.startswith("UNIQUE KEY") or up.startswith("UNIQUE INDEX"):
            m_uq = re.search(r"\(([^)]+)\)", part)
            if m_uq:
                ucols = [c.strip().split("(")[0] for c in m_uq.group(1).split(",")]
                if len(ucols) == 1:
                    unique_cols.add(ucols[0])
            continue
        if up.startswith("KEY ") or up.startswith("INDEX ") or up.startswith("FULLTEXT "):
            continue
        col_defs.append(part)

    cleaned_defs: list[str] = []
    has_ai_pk = False
    for cdef in col_defs:
        cname = cdef.split()[0]
        is_ai = "AUTO_INCREMENT" in cdef.upper()
        cdef = re.sub(r"\bBIGINT\s+UNSIGNED\b|\bINT\s+UNSIGNED\b|\bBIGINT\b|\bINT\b", "INTEGER", cdef, flags=re.IGNORECASE)
        cdef = re.sub(r"\b(LONGTEXT|MEDIUMTEXT|TINYTEXT)\b", "TEXT", cdef, flags=re.IGNORECASE)
        cdef = re.sub(r"\bVARCHAR\s*\(\d+\)", "TEXT", cdef, flags=re.IGNORECASE)
        cdef = re.sub(r"\bAUTO_INCREMENT\b", "", cdef, flags=re.IGNORECASE)
        cdef = re.sub(r"\s{2,}", " ", cdef).strip()
        if is_ai and len(pk_cols) == 1 and pk_cols[0].lower() == cname.lower():
            cdef = f"{cname} INTEGER PRIMARY KEY AUTOINCREMENT"
            has_ai_pk = True
        elif cname in unique_cols and "UNIQUE" not in cdef.upper():
            cdef = cdef + " UNIQUE"
        cleaned_defs.append(cdef)

    if pk_cols and not has_ai_pk:
        cleaned_defs.append(f"PRIMARY KEY ({', '.join(pk_cols)})")

    return f"CREATE TABLE IF NOT EXISTS {tbl_name} (" + ", ".join(cleaned_defs) + ")"


def import_sql_dump(sql_text: str, remap_wp_prefix: bool = True) -> dict[str, Any]:
    """Import an SQL dump (including WordPress `wp_` MySQL/SQLite dumps) into the active database."""
    active_p = ws_config.WS_TABLE_PREFIX
    engine = ws_config.WS_DB_ENGINE
    stmts = _split_sql_statements(sql_text)
    executed = 0
    skipped = 0
    errors: list[str] = []

    ignore_prefixes = (
        "SET ", "LOCK TABLES", "UNLOCK TABLES", "START TRANSACTION",
        "COMMIT", "BEGIN", "CREATE DATABASE", "USE ", "/*", "--",
    )

    for raw_stmt in stmts:
        up = raw_stmt.lstrip().upper()
        if any(up.startswith(ig) for ig in ignore_prefixes):
            skipped += 1
            continue

        stmt = raw_stmt
        if remap_wp_prefix and active_p != "wp_":
            stmt = re.sub(r"\bwp_([a-zA-Z0-9_]+)", rf"{active_p}\1", stmt)

        if engine not in ("mysql", "mariadb"):
            stmt = _translate_mysql_string_escapes(stmt)
            if engine == "sqlite" and up.startswith("CREATE TABLE"):
                stmt = _adapt_mysql_create_for_sqlite(stmt)
            else:
                stmt = stmt.replace("`", "")

        try:
            wsdb.execute(stmt)
            executed += 1
        except Exception as exc:
            skipped += 1
            if len(errors) < 5:
                errors.append(str(exc)[:180])

    return {"executed": executed, "skipped": skipped, "errors": errors}


def _open_target_conn(cfg: dict[str, Any]) -> tuple[Any, str]:
    engine = str(cfg.get("engine", "sqlite")).lower().strip()
    if engine == "sqlite":
        p = Path(str(cfg.get("sqlite_path", "")).strip() or "ws-content/workshop-migrated.db")
        p.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(p), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn, f"SQLite ({p})"
    return open_network_connection(cfg)


def migrate_database(target_cfg: dict[str, Any]) -> dict[str, Any]:
    """
    Create schema and copy all records from the currently active database
    into any target database engine (SQLite, MySQL, MariaDB, PostgreSQL, MSSQL, Oracle).
    """
    src_p = ws_config.WS_TABLE_PREFIX
    src_engine = ws_config.WS_DB_ENGINE
    dst_engine = str(target_cfg.get("engine", "sqlite")).lower().strip()
    dst_p = validate_prefix(str(target_cfg.get("prefix", src_p)))

    dst_conn, ver = _open_target_conn(target_cfg)
    copied_tables = 0
    copied_rows = 0

    try:
        # 1. Initialize schema on target
        ddl_stmts = get_schema_statements(dst_engine, dst_p)
        dst_cur = dst_conn.cursor()
        try:
            for ddl in ddl_stmts:
                dst_cur.execute(ddl)
            dst_conn.commit()
        finally:
            dst_cur.close()

        # 2. Fetch existing tables in source
        raw_src = {t.lower(): t for t in _list_raw_tables()}

        if dst_engine == "sqlite":
            dst_conn.execute("PRAGMA foreign_keys = OFF;")
        elif dst_engine in ("mysql", "mariadb"):
            c = dst_conn.cursor()
            c.execute("SET FOREIGN_KEY_CHECKS = 0")
            c.close()

        for base in ALL_MANAGED_TABLES:
            src_tbl = raw_src.get(f"{src_p}{base}".lower())
            if not src_tbl:
                continue
            q_src = _quote_ident(src_tbl, src_engine)
            rows = wsdb.query(f"SELECT * FROM {q_src}")
            if not rows:
                continue

            dst_tbl = f"{dst_p}{base}"
            q_dst = _quote_ident(dst_tbl, dst_engine)
            cols = list(rows[0].keys())
            q_cols = ", ".join(_quote_ident(c, dst_engine) for c in cols)
            placeholders_q = ", ".join(["?"] * len(cols))

            # Clear destination table first for clean idempotent copy
            del_cur = dst_conn.cursor()
            try:
                del_cur.execute(f"DELETE FROM {q_dst}")
            except Exception:
                pass
            finally:
                del_cur.close()

            if dst_engine == "mssql":
                c_id = dst_conn.cursor()
                try:
                    c_id.execute(f"SET IDENTITY_INSERT {q_dst} ON")
                except Exception:
                    pass
                finally:
                    c_id.close()

            ins_sql_raw = f"INSERT INTO {q_dst} ({q_cols}) VALUES ({placeholders_q})"
            ins_cur = dst_conn.cursor()
            try:
                for row in rows:
                    vals = tuple(row.get(c) for c in cols)
                    adapted_sql, adapted_vals = adapt_sql_and_params(ins_sql_raw, vals, dst_engine)
                    ins_cur.execute(adapted_sql, adapted_vals)
                    copied_rows += 1
                copied_tables += 1
            finally:
                ins_cur.close()

            if dst_engine == "mssql":
                c_id2 = dst_conn.cursor()
                try:
                    c_id2.execute(f"SET IDENTITY_INSERT {q_dst} OFF")
                except Exception:
                    pass
                finally:
                    c_id2.close()

            # Reset PostgreSQL sequence after copying explicit IDs
            if dst_engine == "postgresql" and cols[0].lower() in ("id", "umeta_id", "option_id", "meta_id", "comment_id", "term_id", "term_taxonomy_id", "link_id"):
                pk_name = cols[0]
                seq_cur = dst_conn.cursor()
                try:
                    seq_cur.execute(
                        f"SELECT setval(pg_get_serial_sequence('{dst_tbl}', '{pk_name.lower()}'), COALESCE((SELECT MAX({pk_name.lower()}) FROM {dst_tbl}), 1), true)"
                    )
                except Exception:
                    dst_conn.rollback()
                finally:
                    seq_cur.close()

        if dst_engine == "sqlite":
            dst_conn.execute("PRAGMA foreign_keys = ON;")
        elif dst_engine in ("mysql", "mariadb"):
            c = dst_conn.cursor()
            c.execute("SET FOREIGN_KEY_CHECKS = 1")
            c.close()

        dst_conn.commit()
    except Exception:
        try:
            dst_conn.rollback()
        except Exception:
            pass
        raise
    finally:
        try:
            dst_conn.close()
        except Exception:
            pass

    return {
        "target_engine": dst_engine,
        "target_version": ver,
        "target_prefix": dst_p,
        "copied_tables": copied_tables,
        "copied_rows": copied_rows,
    }


def get_table_row(table: str, pk_col: str, pk_val: str) -> dict[str, Any] | None:
    """Fetch a single row safely for editing."""
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Unknown table: {table}")
    cols = get_table_columns(table)
    if pk_col not in {c["name"] for c in cols}:
        raise ValueError(f"Unknown primary key column: {pk_col}")
    engine = ws_config.WS_DB_ENGINE
    q_tbl = _quote_ident(table, engine)
    q_pk = _quote_ident(pk_col, engine)
    return wsdb.get_row(f"SELECT * FROM {q_tbl} WHERE {q_pk} = ? LIMIT 1", (pk_val,))


def update_table_row(table: str, pk_col: str, pk_val: str, values: dict[str, str]) -> int:
    """Update columns of a row safely using parameterized SQL."""
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Unknown table: {table}")
    cols = get_table_columns(table)
    allowed = {c["name"] for c in cols}
    if pk_col not in allowed:
        raise ValueError(f"Unknown primary key column: {pk_col}")
    engine = ws_config.WS_DB_ENGINE
    q_tbl = _quote_ident(table, engine)
    q_pk = _quote_ident(pk_col, engine)

    set_parts: list[str] = []
    set_vals: list[Any] = []
    for k, v in values.items():
        if k in allowed and k != pk_col:
            set_parts.append(f"{_quote_ident(k, engine)} = ?")
            set_vals.append(v)

    if not set_parts:
        raise ValueError("No editable columns provided.")
    set_vals.append(pk_val)
    return wsdb.update(f"UPDATE {q_tbl} SET {', '.join(set_parts)} WHERE {q_pk} = ?", tuple(set_vals))


def get_table_indexes(table: str) -> list[dict[str, Any]]:
    """Inspect indexes defined on a table across supported engines."""
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Unknown table: {table}")
    engine = ws_config.WS_DB_ENGINE
    q_tbl = _quote_ident(table, engine)

    if engine == "sqlite":
        rows = wsdb.query(f"PRAGMA index_list({q_tbl})")
        out: list[dict[str, Any]] = []
        for r in rows:
            idx_name = str(r.get("name") or "")
            cols_rows = wsdb.query(f"PRAGMA index_info({_quote_ident(idx_name, engine)})") if re.fullmatch(r"[a-zA-Z0-9_]+", idx_name) else []
            out.append({
                "name": idx_name,
                "unique": bool(r.get("unique")),
                "columns": ", ".join(str(cr.get("name") or "") for cr in cols_rows),
            })
        return out
    if engine in ("mysql", "mariadb"):
        rows = wsdb.query(f"SHOW INDEX FROM {q_tbl}")
        return [
            {
                "name": str(r.get("Key_name") or ""),
                "unique": not bool(r.get("Non_unique", 1)),
                "columns": str(r.get("Column_name") or ""),
            }
            for r in rows
        ]
    if engine == "postgresql":
        rows = wsdb.query(
            "SELECT indexname AS name, indexdef AS def FROM pg_indexes WHERE schemaname = 'public' AND LOWER(tablename) = LOWER(?)",
            (table,),
        )
        return [
            {
                "name": str(r.get("name") or ""),
                "unique": "UNIQUE" in str(r.get("def") or "").upper(),
                "columns": str(r.get("def") or ""),
            }
            for r in rows
        ]
    return []


_SAFE_TYPE_MAP: dict[str, dict[str, str]] = {
    "TEXT": {"sqlite": "TEXT DEFAULT ''", "mysql": "TEXT", "mariadb": "TEXT", "postgresql": "TEXT DEFAULT ''", "mssql": "NVARCHAR(MAX) DEFAULT ''", "oracle": "CLOB DEFAULT ''"},
    "VARCHAR": {"sqlite": "TEXT DEFAULT ''", "mysql": "VARCHAR(255) NOT NULL DEFAULT ''", "mariadb": "VARCHAR(255) NOT NULL DEFAULT ''", "postgresql": "VARCHAR(255) NOT NULL DEFAULT ''", "mssql": "NVARCHAR(255) NOT NULL DEFAULT ''", "oracle": "VARCHAR2(255) DEFAULT ''"},
    "INTEGER": {"sqlite": "INTEGER DEFAULT 0", "mysql": "BIGINT NOT NULL DEFAULT 0", "mariadb": "BIGINT NOT NULL DEFAULT 0", "postgresql": "BIGINT NOT NULL DEFAULT 0", "mssql": "BIGINT NOT NULL DEFAULT 0", "oracle": "NUMBER DEFAULT 0"},
    "BOOLEAN": {"sqlite": "INTEGER DEFAULT 0", "mysql": "TINYINT(1) NOT NULL DEFAULT 0", "mariadb": "TINYINT(1) NOT NULL DEFAULT 0", "postgresql": "BOOLEAN NOT NULL DEFAULT FALSE", "mssql": "BIT NOT NULL DEFAULT 0", "oracle": "NUMBER(1) DEFAULT 0"},
    "DATETIME": {"sqlite": "TEXT DEFAULT ''", "mysql": "VARCHAR(32) NOT NULL DEFAULT ''", "mariadb": "VARCHAR(32) NOT NULL DEFAULT ''", "postgresql": "TEXT NOT NULL DEFAULT ''", "mssql": "NVARCHAR(64) NOT NULL DEFAULT ''", "oracle": "VARCHAR2(64) DEFAULT ''"},
}


def create_custom_table(raw_name: str, columns: list[dict[str, str]]) -> str:
    """Create a custom table cleanly across all 6 DB dialects with active prefix."""
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", (raw_name or "").strip()).strip("_")
    if not cleaned or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,48}", cleaned):
        raise ValueError("Table name must start with a letter and use only letters, digits, or underscores.")
    p = ws_config.WS_TABLE_PREFIX
    full_name = cleaned if cleaned.startswith(p) else f"{p}{cleaned}"
    if full_name.lower() in {t.lower() for t in _list_raw_tables()}:
        raise ValueError(f"Table '{full_name}' already exists.")

    engine = ws_config.WS_DB_ENGINE
    q_tbl = _quote_ident(full_name, engine)

    col_defs: list[str] = []
    if engine == "sqlite":
        col_defs.append("id INTEGER PRIMARY KEY AUTOINCREMENT")
    elif engine in ("mysql", "mariadb"):
        col_defs.append("`id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT")
    elif engine == "postgresql":
        col_defs.append("id BIGSERIAL PRIMARY KEY")
    elif engine == "mssql":
        col_defs.append("id BIGINT IDENTITY(1,1) PRIMARY KEY")
    elif engine == "oracle":
        col_defs.append("id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY")

    seen_cols = {"id"}
    for col in columns:
        cname = re.sub(r"[^a-zA-Z0-9_]", "_", (col.get("name") or "").strip()).lower()
        if not cname or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,40}", cname) or cname in seen_cols:
            continue
        seen_cols.add(cname)
        ctype = str(col.get("type") or "TEXT").upper()
        sql_type = _SAFE_TYPE_MAP.get(ctype, _SAFE_TYPE_MAP["TEXT"]).get(engine, "TEXT")
        col_defs.append(f"{_quote_ident(cname, engine)} {sql_type}")

    if engine in ("mysql", "mariadb"):
        col_defs.append("PRIMARY KEY (`id`)")
        ddl = f"CREATE TABLE IF NOT EXISTS {q_tbl} ({', '.join(col_defs)}) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
    else:
        ddl = f"CREATE TABLE IF NOT EXISTS {q_tbl} ({', '.join(col_defs)})"

    wsdb.execute(ddl)
    return full_name


def add_table_column(table: str, col_name: str, col_type: str = "TEXT") -> None:
    """Safely add a typed column to an existing table."""
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Unknown table: {table}")
    cname = re.sub(r"[^a-zA-Z0-9_]", "_", (col_name or "").strip()).lower()
    if not cname or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,40}", cname):
        raise ValueError("Invalid column name.")
    existing = {c["name"].lower() for c in get_table_columns(table)}
    if cname in existing:
        raise ValueError(f"Column '{cname}' already exists in '{table}'.")
    engine = ws_config.WS_DB_ENGINE
    sql_type = _SAFE_TYPE_MAP.get(col_type.upper(), _SAFE_TYPE_MAP["TEXT"]).get(engine, "TEXT")
    q_tbl = _quote_ident(table, engine)
    q_col = _quote_ident(cname, engine)
    wsdb.execute(f"ALTER TABLE {q_tbl} ADD COLUMN {q_col} {sql_type}" if engine != "mssql" else f"ALTER TABLE {q_tbl} ADD {q_col} {sql_type}")


def drop_custom_table(table: str) -> None:
    """Drop a non-core custom table safely (protects WordPress core & Workshop system tables)."""
    raw_tables = _list_raw_tables()
    if table not in raw_tables:
        raise ValueError(f"Unknown table: {table}")
    p = ws_config.WS_TABLE_PREFIX
    protected = {f"{p}{t}".lower() for t in ALL_MANAGED_TABLES}
    if table.lower() in protected:
        raise ValueError(f"Protected WordPress/Workshop core table '{table}' cannot be dropped.")
    engine = ws_config.WS_DB_ENGINE
    wsdb.execute(f"DROP TABLE IF EXISTS {_quote_ident(table, engine)}")


def get_database_stats() -> dict[str, Any]:
    """Return engine telemetry: server version, storage size, total tables, and total rows."""
    engine = ws_config.WS_DB_ENGINE
    tables = list_tables_with_counts()
    total_rows = sum(int(t["rows"]) for t in tables)
    size_label = "Remote Server"
    server_ver = engine.upper()

    try:
        if engine == "sqlite":
            server_ver = f"SQLite {wsdb.get_var('SELECT sqlite_version()')}"
            p = Path(ws_config.WS_DB_PATH)
            if p.is_file():
                kb = p.stat().st_size / 1024.0
                size_label = f"{kb / 1024.0:.2f} MB" if kb >= 1024 else f"{kb:.1f} KB"
        elif engine in ("mysql", "mariadb"):
            server_ver = str(wsdb.get_var("SELECT VERSION()") or engine)
            b = wsdb.get_var(
                "SELECT COALESCE(SUM(data_length + index_length), 0) FROM information_schema.tables WHERE table_schema = DATABASE()"
            )
            if b is not None:
                kb = float(b) / 1024.0
                size_label = f"{kb / 1024.0:.2f} MB" if kb >= 1024 else f"{kb:.1f} KB"
        elif engine == "postgresql":
            server_ver = str(wsdb.get_var("SELECT version()") or "PostgreSQL").split(",")[0]
            b = wsdb.get_var("SELECT pg_database_size(current_database())")
            if b is not None:
                kb = float(b) / 1024.0
                size_label = f"{kb / 1024.0:.2f} MB" if kb >= 1024 else f"{kb:.1f} KB"
        elif engine == "mssql":
            server_ver = str(wsdb.get_var("SELECT @@VERSION") or "SQL Server").splitlines()[0]
        elif engine == "oracle":
            server_ver = "Oracle Database (Thin)"
    except Exception:
        pass

    return {
        "engine": engine,
        "server_version": server_ver,
        "storage_size": size_label,
        "table_count": len(tables),
        "total_rows": total_rows,
    }


_PROFILES_FILE = ws_config.WS_CONTENT_DIR / "db-profiles.json"


def _read_raw_profiles() -> list[dict[str, Any]]:
    import json
    if not _PROFILES_FILE.is_file():
        return []
    try:
        data = json.loads(_PROFILES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _write_raw_profiles(profiles: list[dict[str, Any]]) -> None:
    import json
    import os
    ws_config.WS_CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    _PROFILES_FILE.write_text(json.dumps(profiles, indent=2), encoding="utf-8")
    try:
        os.chmod(str(_PROFILES_FILE), 0o600)
    except Exception:
        pass


def list_db_profiles() -> list[dict[str, Any]]:
    """Return saved connection profiles with passwords redacted for safe UI display."""
    out: list[dict[str, Any]] = []
    for p in _read_raw_profiles():
        out.append({
            "id": str(p.get("id") or ""),
            "label": str(p.get("label") or ""),
            "engine": str(p.get("engine") or "sqlite"),
            "host": str(p.get("host") or ""),
            "port": int(p.get("port") or 0),
            "database": str(p.get("database") or ""),
            "user": str(p.get("user") or ""),
            "has_password": bool(p.get("password")),
            "ssl": bool(p.get("ssl")),
            "sqlite_path": str(p.get("sqlite_path") or ""),
            "prefix": str(p.get("prefix") or "ws_"),
        })
    return out


def save_db_profile(label: str, cfg: dict[str, Any]) -> str:
    """Save or update a named database connection profile securely on disk."""
    import uuid
    clean_label = (label or "").strip() or f"{str(cfg.get('engine', 'sqlite')).upper()} Profile"
    pid = str(uuid.uuid4())[:8]
    profiles = _read_raw_profiles()
    profiles.insert(0, {
        "id": pid,
        "label": clean_label,
        "engine": str(cfg.get("engine", "sqlite")).lower().strip(),
        "host": str(cfg.get("host", "127.0.0.1")).strip(),
        "port": int(cfg.get("port") or 0),
        "database": str(cfg.get("database", "workshop")).strip(),
        "user": str(cfg.get("user", "")).strip(),
        "password": str(cfg.get("password", "")),
        "ssl": bool(cfg.get("ssl", False)),
        "sqlite_path": str(cfg.get("sqlite_path", "")).strip(),
        "prefix": validate_prefix(str(cfg.get("prefix", "ws_"))),
    })
    _write_raw_profiles(profiles[:12])
    return pid


def get_profile_with_secret(profile_id: str) -> dict[str, Any] | None:
    """Fetch full connection config for a saved profile strictly server-side."""
    for p in _read_raw_profiles():
        if str(p.get("id")) == str(profile_id):
            return dict(p)
    return None


def delete_db_profile(profile_id: str) -> None:
    profiles = [p for p in _read_raw_profiles() if str(p.get("id")) != str(profile_id)]
    _write_raw_profiles(profiles)

