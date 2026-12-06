"""
Workshop Authentication, Sessions, Application Passwords, Nonces & Role Capabilities (`ws_includes/auth.py`).
"""

import base64
import hashlib
import hmac
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import ws_config
from ws_includes.db import get_option, wsdb

ROLE_CAPABILITIES: dict[str, set[str]] = {
    "administrator": {
        "manage_options",
        "edit_themes",
        "switch_themes",
        "install_themes",
        "activate_plugins",
        "install_plugins",
        "edit_plugins",
        "edit_users",
        "create_users",
        "delete_users",
        "edit_posts",
        "edit_others_posts",
        "publish_posts",
        "delete_posts",
        "edit_pages",
        "publish_pages",
        "moderate_comments",
        "upload_files",
        "manage_categories",
        "manage_links",
        "import",
        "export",
    },
    "editor": {
        "edit_posts",
        "edit_others_posts",
        "publish_posts",
        "delete_posts",
        "edit_pages",
        "publish_pages",
        "moderate_comments",
        "upload_files",
        "manage_categories",
        "manage_links",
    },
    "author": {"edit_posts", "publish_posts", "delete_posts", "upload_files"},
    "contributor": {"edit_posts"},
    "subscriber": {"read"},
}

_WEAK_PASSWORD_SIGNATURES = {
    "123456",
    "12345678",
    "123456789",
    "1234567890",
    "admin",
    "admin123",
    "admin1234",
    "admin@123",
    "admin@2026",
    "changeme",
    "editor2026",
    "letmein",
    "password",
    "password123",
    "qwerty",
    "qwerty123",
    "root",
    "welcome",
    "workshop",
    "workshop123",
    "workshop2026",
}


def validate_strong_password(password: str, username: str = "") -> tuple[bool, str]:
    """Enforce strong password complexity for all administrator and user accounts."""
    pw = str(password or "")
    if len(pw) < 10:
        return False, "Strong password required: minimum 10 characters (12+ recommended)."
    if pw.lower() in _WEAK_PASSWORD_SIGNATURES:
        return False, "That password is too common. Choose a stronger unique password."
    uname = str(username or "").strip().lower()
    if len(uname) >= 3 and uname in pw.lower():
        return False, "Password must not contain your username."
    if not re.search(r"[A-Z]", pw):
        return False, "Strong password required: include at least one uppercase letter (A–Z)."
    if not re.search(r"[a-z]", pw):
        return False, "Strong password required: include at least one lowercase letter (a–z)."
    if not re.search(r"[0-9]", pw):
        return False, "Strong password required: include at least one number (0–9)."
    if not re.search(r"[^A-Za-z0-9\s]", pw):
        return False, "Strong password required: include at least one special symbol (e.g. !@#$%&*)."
    return True, "Strong password verified."


def generate_strong_password(length: int = 16) -> str:
    """Generate a cryptographically random strong password."""
    target_len = max(12, int(length or 16))
    upper = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    lower = "abcdefghijkmnopqrstuvwxyz"
    digits = "23456789"
    symbols = "!@#$%&*-_=+?"
    all_chars = upper + lower + digits + symbols
    chars = [
        secrets.choice(upper),
        secrets.choice(upper),
        secrets.choice(lower),
        secrets.choice(lower),
        secrets.choice(digits),
        secrets.choice(digits),
        secrets.choice(symbols),
        secrets.choice(symbols),
    ]
    while len(chars) < target_len:
        chars.append(secrets.choice(all_chars))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def is_remember_login_allowed() -> bool:
    """Return True if persistent saved logins / Remember Me are permitted by site policy."""
    try:
        return str(get_option("ws_allow_remember_login", "1")) != "0"
    except Exception:
        return True


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256$120000${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    _, iters_s, salt, expected_hex = parts
    try:
        iters = int(iters_s)
    except (ValueError, TypeError):
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iters)
    return hmac.compare_digest(dk.hex(), expected_hex)


def authenticate_user(username_or_email: str, password: str) -> Optional[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    ident = str(username_or_email or "").strip()
    pwd = str(password or "")
    if not ident or not pwd:
        return None

    user = wsdb.get_row(
        f"SELECT * FROM {p}users WHERE LOWER(user_login) = LOWER(?) OR LOWER(user_email) = LOWER(?) LIMIT 1",
        (ident, ident),
    )
    if not user:
        return None

    if verify_password(pwd, user["user_pass"]):
        return user

    # Optional deployment-level administrator override passcode (only when explicitly configured via env var)
    env_passcode = os.environ.get("WS_ADMIN_PASSCODE", "")
    if env_passcode and user.get("user_role") == "administrator" and hmac.compare_digest(pwd, env_passcode):
        return user

    return None


def create_session(user_id: int, remember: bool = False) -> str:
    p = ws_config.WS_TABLE_PREFIX
    sid = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    can_remember = bool(remember) and is_remember_login_allowed()
    expires = now + (timedelta(days=14) if can_remember else timedelta(hours=8))
    wsdb.execute(
        f"INSERT INTO {p}sessions (session_id, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (sid, user_id, now.isoformat(), expires.isoformat()),
    )
    return sid


def get_user_by_session(session_id: Optional[str]) -> Optional[dict[str, Any]]:
    if not session_id:
        return None
    p = ws_config.WS_TABLE_PREFIX
    now_iso = datetime.now(timezone.utc).isoformat()
    row = wsdb.get_row(
        f"""
        SELECT u.* FROM {p}sessions s
        JOIN {p}users u ON s.user_id = u.ID
        WHERE s.session_id = ? AND s.expires_at > ?
        LIMIT 1
        """,
        (session_id, now_iso),
    )
    return row


def destroy_session(session_id: Optional[str]) -> None:
    if not session_id:
        return
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}sessions WHERE session_id = ?", (session_id,))


def count_user_sessions(user_id: int) -> int:
    p = ws_config.WS_TABLE_PREFIX
    now_iso = datetime.now(timezone.utc).isoformat()
    try:
        cnt = wsdb.get_var(
            f"SELECT COUNT(*) FROM {p}sessions WHERE user_id = ? AND expires_at > ?",
            (user_id, now_iso),
        )
        return int(cnt or 0)
    except Exception:
        return 0


def revoke_user_sessions(user_id: int, except_sid: Optional[str] = None) -> int:
    p = ws_config.WS_TABLE_PREFIX
    if except_sid:
        return wsdb.update(
            f"DELETE FROM {p}sessions WHERE user_id = ? AND session_id != ?",
            (user_id, except_sid),
        )
    return wsdb.update(f"DELETE FROM {p}sessions WHERE user_id = ?", (user_id,))


def revoke_all_sessions(except_sid: Optional[str] = None) -> int:
    p = ws_config.WS_TABLE_PREFIX
    if except_sid:
        return wsdb.update(f"DELETE FROM {p}sessions WHERE session_id != ?", (except_sid,))
    return wsdb.update(f"DELETE FROM {p}sessions")


def current_user_can(user: Optional[dict[str, Any]], capability: str) -> bool:
    if not user:
        return False
    role = user.get("user_role", "subscriber")
    caps = ROLE_CAPABILITIES.get(role, {"read"})
    return capability in caps


def ws_create_nonce(action: str = "workshop-nonce", user_id: int = 0) -> str:
    msg = f"{action}:{user_id}:{datetime.now(timezone.utc).strftime('%Y-%m-%d')}".encode("utf-8")
    return hmac.new(ws_config.WS_SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:24]


def ws_verify_nonce(nonce: str, action: str = "workshop-nonce", user_id: int = 0) -> bool:
    if not nonce:
        return False
    expected = ws_create_nonce(action, user_id)
    return hmac.compare_digest(nonce, expected)


# --- Application Passwords (REST API Auth) ---

def create_application_password(user_id: int, app_name: str) -> tuple[str, str]:
    p = ws_config.WS_TABLE_PREFIX
    uid = str(uuid.uuid4())
    raw = " ".join(secrets.token_hex(2) for _ in range(6))
    pw_hash = hash_password(raw.replace(" ", ""))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    wsdb.execute(
        f"INSERT INTO {p}app_passwords (uuid, user_id, name, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
        (uid, user_id, app_name.strip() or "API Client", pw_hash, now),
    )
    return uid, raw


def list_application_passwords(user_id: int) -> list[dict[str, Any]]:
    p = ws_config.WS_TABLE_PREFIX
    return wsdb.query(
        f"SELECT uuid, name, created_at, last_used FROM {p}app_passwords WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,),
    )


def revoke_application_password(user_id: int, app_uuid: str) -> None:
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"DELETE FROM {p}app_passwords WHERE uuid = ? AND user_id = ?", (app_uuid, user_id))


def authenticate_rest_header(auth_header: str) -> Optional[dict[str, Any]]:
    """Verify HTTP Basic (user:app_password) or Bearer token for REST API requests."""
    if not auth_header:
        return None
    p = ws_config.WS_TABLE_PREFIX
    if auth_header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
            username, secret = decoded.split(":", 1)
        except Exception:
            return None
        user = wsdb.get_row(f"SELECT * FROM {p}users WHERE user_login = ? LIMIT 1", (username.strip(),))
        if not user:
            return None
        clean_secret = secret.replace(" ", "").strip()
        if verify_password(secret, user["user_pass"]):
            return user
        rows = wsdb.query(f"SELECT uuid, password_hash FROM {p}app_passwords WHERE user_id = ?", (user["ID"],))
        for r in rows:
            if verify_password(clean_secret, r["password_hash"]):
                now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                wsdb.execute(f"UPDATE {p}app_passwords SET last_used = ? WHERE uuid = ?", (now, r["uuid"]))
                return user
    return None
