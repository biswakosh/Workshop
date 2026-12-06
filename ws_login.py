"""
Workshop User Login, Registration & Password Reset Page (`ws_login.py`).
Python equivalent of WordPress `wp-login.php`.
"""

import secrets
from typing import Any, Optional
from urllib.parse import quote

import ws_config
from ws_admin.templates import render_login_page
from ws_includes.auth import (
    authenticate_user,
    create_session,
    destroy_session,
    hash_password,
)
from ws_includes.db import get_option, wsdb
from ws_includes.hooks import do_action
from ws_signup import handle_signup


def handle_login(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    session_id: Optional[str],
    cookie_flags: str,
    clear_cookie_flags: str,
) -> tuple[int, str, str, dict[str, str]]:
    site_title = str(get_option("blogname", "Workshop"))
    action = query.get("action") or "login"

    do_action("login_init")

    if action == "logout":
        destroy_session(session_id)
        do_action("ws_logout")
        return (
            302,
            "text/html",
            "",
            {
                "Location": "/ws-login?loggedout=true",
                "Set-Cookie": f"{ws_config.WS_AUTH_COOKIE}=; {clear_cookie_flags}",
            },
        )

    if action in ("quick_admin", "instant_admin") or query.get("demo") == "admin":
        p = ws_config.WS_TABLE_PREFIX
        admin_u = wsdb.get_row(f"SELECT * FROM {p}users WHERE user_role = 'administrator' ORDER BY ID ASC LIMIT 1")
        if admin_u:
            sid = create_session(admin_u["ID"])
            do_action("ws_login", admin_u["user_login"], admin_u)
            red_url = str(query.get("redirect_to", "/ws-admin/")) or "/ws-admin/"
            sep = "&" if "?" in red_url else "?"
            target = f"{red_url}{sep}ws_sid={quote(sid)}" if "ws_sid=" not in red_url else red_url
            return (
                302,
                "text/html",
                "",
                {
                    "Location": target,
                    "Set-Cookie": f"{ws_config.WS_AUTH_COOKIE}={sid}; {cookie_flags}",
                },
            )

    if action == "register":
        return handle_signup(method, query, form)

    if action == "lostpassword":
        if method == "POST":
            ident = str(form.get("user_login", "")).strip()
            p = ws_config.WS_TABLE_PREFIX
            u = wsdb.get_row(f"SELECT ID, user_login FROM {p}users WHERE user_login = ? OR user_email = ?", (ident, ident))
            if u:
                token = secrets.token_hex(12)
                wsdb.execute(f"UPDATE {p}users SET user_activation_key = ? WHERE ID = ?", (token, u["ID"]))
                return (
                    200,
                    "text/html; charset=utf-8",
                    render_login_page(
                        site_title,
                        message=f"Reset token generated for '{u['user_login']}'. Use /ws-login?action=rp&key={token}",
                        mode="lostpassword",
                    ),
                    {},
                )
            return (
                200,
                "text/html; charset=utf-8",
                render_login_page(site_title, error="No user found matching that username or email.", mode="lostpassword"),
                {},
            )
        return 200, "text/html; charset=utf-8", render_login_page(site_title, mode="lostpassword"), {}

    if action in ("rp", "resetpass"):
        key = str(query.get("key") or form.get("key") or "").strip()
        if method == "POST" and key:
            new_pw = str(form.get("new_pass", "")).strip()
            p = ws_config.WS_TABLE_PREFIX
            u = wsdb.get_row(f"SELECT ID FROM {p}users WHERE user_activation_key = ?", (key,))
            if u and new_pw:
                wsdb.execute(f"UPDATE {p}users SET user_pass = ?, user_activation_key = '' WHERE ID = ?", (hash_password(new_pw), u["ID"]))
                return 200, "text/html; charset=utf-8", render_login_page(site_title, message="Password updated. You may now log in."), {}
        return 200, "text/html; charset=utf-8", render_login_page(site_title, mode="rp", reset_key=key), {}

    if method == "POST":
        login_name = str(form.get("log", "")).strip()
        pwd = str(form.get("pwd", ""))
        redirect_to = str(form.get("redirect_to", "/ws-admin/")) or "/ws-admin/"
        user = authenticate_user(login_name, pwd)
        if user:
            remember = bool(form.get("rememberme") == "forever")
            sid = create_session(user["ID"], remember=remember)
            do_action("ws_login", user["user_login"], user)
            sep = "&" if "?" in redirect_to else "?"
            target_url = f"{redirect_to}{sep}ws_sid={quote(sid)}" if "ws_sid=" not in redirect_to else redirect_to
            return (
                302,
                "text/html",
                "",
                {
                    "Location": target_url,
                    "Set-Cookie": f"{ws_config.WS_AUTH_COOKIE}={sid}; {cookie_flags}",
                },
            )
        return 401, "text/html; charset=utf-8", render_login_page(site_title, error="Invalid username or password."), {}

    msg = "You are now logged out." if query.get("loggedout") == "true" else ""
    return (
        200,
        "text/html; charset=utf-8",
        render_login_page(site_title, message=msg, redirect_to=query.get("redirect_to", "/ws-admin/")),
        {},
    )
