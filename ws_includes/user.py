"""
Workshop User APIs (`ws_includes/user.py`).
Python equivalent of WordPress `wp-includes/user.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.auth import hash_password
from ws_includes.class_ws_user import WS_User
from ws_includes.db import (
    delete_user_meta as _delete_user_meta,
    get_user_meta as _get_user_meta,
    update_user_meta as _update_user_meta,
    wsdb,
)
from ws_includes.formatting import now_iso, slugify
from ws_includes.hooks import do_action

_current_auth_user: WS_User | None = None


def set_current_user(user: int | dict[str, Any] | WS_User | None) -> None:
    """Set global current user for the request."""
    global _current_auth_user
    if isinstance(user, WS_User):
        _current_auth_user = user
    elif isinstance(user, dict):
        _current_auth_user = WS_User(user)
    elif str(user).isdigit():
        _current_auth_user = WS_User.get_instance(int(user))
    else:
        _current_auth_user = None


def wp_get_current_user() -> WS_User:
    """Retrieve the current user object."""
    global _current_auth_user
    if _current_auth_user is None:
        _current_auth_user = WS_User()
    return _current_auth_user


def get_userdata(user_id: int) -> Optional[WS_User]:
    """Retrieve user info by user ID."""
    return WS_User.get_instance(user_id)


def get_user_by(field: str, value: Any) -> Optional[WS_User]:
    """Retrieve user info by a given field (id, slug, email, login)."""
    p = ws_config.WS_TABLE_PREFIX
    field = field.lower()
    col = {
        "id": "ID",
        "slug": "user_nicename",
        "email": "user_email",
        "login": "user_login",
    }.get(field, "user_login")
    row = wsdb.get_row(f"SELECT * FROM {p}users WHERE {col} = ?", (value,))
    return WS_User(row) if row else None


def wp_create_user(username: str, password: str, email: str = "") -> int:
    """Create a new user with standard subscriber role."""
    p = ws_config.WS_TABLE_PREFIX
    now = now_iso()
    uid = wsdb.execute(
        f"""
        INSERT INTO {p}users (
            user_login, user_pass, user_nicename, user_email, user_registered, display_name, user_role
        ) VALUES (?, ?, ?, ?, ?, ?, 'subscriber')
        """,
        (username, hash_password(password), slugify(username), email, now, username),
    )
    do_action("user_register", uid)
    return uid


def wp_update_user(userdata: dict[str, Any]) -> int:
    """Update a user in the database."""
    uid = int(userdata.get("ID", 0))
    if not uid:
        return 0
    p = ws_config.WS_TABLE_PREFIX
    updates = []
    vals = []
    if "user_email" in userdata:
        updates.append("user_email = ?")
        vals.append(userdata["user_email"])
    if "display_name" in userdata:
        updates.append("display_name = ?")
        vals.append(userdata["display_name"])
    if "user_pass" in userdata and userdata["user_pass"]:
        updates.append("user_pass = ?")
        vals.append(hash_password(userdata["user_pass"]))
    if "user_role" in userdata:
        updates.append("user_role = ?")
        vals.append(userdata["user_role"])
    if updates:
        vals.append(uid)
        wsdb.execute(f"UPDATE {p}users SET {', '.join(updates)} WHERE ID = ?", tuple(vals))
        do_action("profile_update", uid, userdata)
    return uid


def wp_delete_user(user_id: int, reassign: int | None = None) -> bool:
    """Delete a user and optionally reassign posts."""
    p = ws_config.WS_TABLE_PREFIX
    if reassign:
        wsdb.execute(f"UPDATE {p}posts SET post_author = ? WHERE post_author = ?", (reassign, user_id))
    wsdb.execute(f"DELETE FROM {p}users WHERE ID = ?", (user_id,))
    wsdb.execute(f"DELETE FROM {p}usermeta WHERE user_id = ?", (user_id,))
    do_action("deleted_user", user_id)
    return True


def wp_set_password(password: str, user_id: int) -> None:
    """Update a user's password."""
    p = ws_config.WS_TABLE_PREFIX
    wsdb.execute(f"UPDATE {p}users SET user_pass = ? WHERE ID = ?", (hash_password(password), user_id))
    do_action("password_reset", get_userdata(user_id), password)


def user_can(user: int | WS_User | dict[str, Any], capability: str, *args: Any) -> bool:
    """Whether a particular user has capability."""
    u = WS_User.get_instance(user) if isinstance(user, int) else (WS_User(user) if isinstance(user, dict) else user)
    return u.has_cap(capability, *args) if u else False


def current_user_can(capability: str, *args: Any) -> bool:
    """Whether the current user has the given capability."""
    u = wp_get_current_user()
    return u.has_cap(capability, *args)


def is_user_logged_in() -> bool:
    """Whether the current user is logged in."""
    u = wp_get_current_user()
    return bool(u and u.ID > 0)


def get_user_meta(user_id: int, key: str = "", single: bool = False) -> Any:
    return _get_user_meta(user_id, key, single)


def update_user_meta(user_id: int, meta_key: str, meta_value: Any, prev_value: Any = "") -> bool:
    _update_user_meta(user_id, meta_key, meta_value)
    return True


def delete_user_meta(user_id: int, meta_key: str, meta_value: Any = "") -> bool:
    _delete_user_meta(user_id, meta_key)
    return True


def add_user_meta(user_id: int, meta_key: str, meta_value: Any, unique: bool = False) -> bool:
    _update_user_meta(user_id, meta_key, meta_value)
    return True


def get_users(args: dict[str, Any] | None = None) -> list[WS_User]:
    """Retrieve list of users matching optional query args."""
    args = args or {}
    p = ws_config.WS_TABLE_PREFIX
    role = args.get("role", "")
    search = args.get("search", "")
    number = int(args.get("number", 50))
    where = ["1=1"]
    params: list[Any] = []
    if role:
        where.append("user_role = ?")
        params.append(role)
    if search:
        where.append("(user_login LIKE ? OR display_name LIKE ? OR user_email LIKE ?)")
        like = f"%{search}%"
        params.extend([like, like, like])
    rows = wsdb.query(
        f"SELECT * FROM {p}users WHERE {' AND '.join(where)} ORDER BY ID ASC LIMIT ?",
        tuple(params) + (number,),
    )
    return [WS_User(r) for r in rows]

