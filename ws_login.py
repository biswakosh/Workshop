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
    is_remember_login_allowed,
    revoke_user_sessions,
    validate_strong_password,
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
    current_user: Optional[dict[str, Any]] = None,
    session_cookie_flags: Optional[str] = None,
) -> tuple[int, str, str, dict[str, str]]:
    site_title = str(get_option("blogname", "Workshop"))
    action = str(query.get("action") or form.get("action") or "login").strip().lower()
    allow_remember = is_remember_login_allowed()

    do_action("login_init")

    if action in ("logout", "forget", "unsave"):
        if current_user and action in ("forget", "unsave"):
            revoke_user_sessions(current_user["ID"])
        else:
            destroy_session(session_id)
        do_action("ws_logout")
        red = "/ws-login?unsaved=true" if action in ("forget", "unsave") else "/ws-login?loggedout=true"
        return (
            302,
            "text/html",
            "",
            {
                "Location": red,
                "Set-Cookie": f"{ws_config.WS_AUTH_COOKIE}=; {clear_cookie_flags}",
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
                        allow_remember=allow_remember,
                    ),
                    {},
                )
            return (
                200,
                "text/html; charset=utf-8",
                render_login_page(
                    site_title,
                    error="No user found matching that username or email.",
                    mode="lostpassword",
                    allow_remember=allow_remember,
                ),
                {},
            )
        return 200, "text/html; charset=utf-8", render_login_page(site_title, mode="lostpassword", allow_remember=allow_remember), {}

    if action in ("rp", "resetpass"):
        key = str(query.get("key") or form.get("key") or "").strip()
        if method == "POST" and key:
            new_pw = str(form.get("new_pass", ""))
            p = ws_config.WS_TABLE_PREFIX
            u = wsdb.get_row(f"SELECT ID, user_login FROM {p}users WHERE user_activation_key = ?", (key,))
            if not u:
                return (
                    400,
                    "text/html; charset=utf-8",
                    render_login_page(site_title, error="Invalid or expired password reset key.", mode="lostpassword", allow_remember=allow_remember),
                    {},
                )
            ok_pw, pw_msg = validate_strong_password(new_pw, u.get("user_login", ""))
            if not ok_pw:
                return (
                    400,
                    "text/html; charset=utf-8",
                    render_login_page(site_title, error=pw_msg, mode="rp", reset_key=key, allow_remember=allow_remember),
                    {},
                )
            wsdb.execute(f"UPDATE {p}users SET user_pass = ?, user_activation_key = '' WHERE ID = ?", (hash_password(new_pw), u["ID"]))
            revoke_user_sessions(u["ID"])
            return 200, "text/html; charset=utf-8", render_login_page(site_title, message="Strong password updated. You may now sign in.", allow_remember=allow_remember), {}
        return 200, "text/html; charset=utf-8", render_login_page(site_title, mode="rp", reset_key=key, allow_remember=allow_remember), {}

    if method == "POST":
        login_name = str(form.get("log", "")).strip()
        pwd = str(form.get("pwd", ""))
        redirect_to = str(form.get("redirect_to", "/ws-admin/")) or "/ws-admin/"
        user = authenticate_user(login_name, pwd)
        if user:
            remember = allow_remember and bool(form.get("rememberme") == "forever")
            sid = create_session(user["ID"], remember=remember)
            do_action("ws_login", user["user_login"], user)
            sep = "&" if "?" in redirect_to else "?"
            target_url = f"{redirect_to}{sep}ws_sid={quote(sid)}" if "ws_sid=" not in redirect_to else redirect_to
            eff_flags = cookie_flags if remember else (session_cookie_flags or cookie_flags.replace("; Max-Age=1209600", ""))
            return (
                302,
                "text/html",
                "",
                {
                    "Location": target_url,
                    "Set-Cookie": f"{ws_config.WS_AUTH_COOKIE}={sid}; {eff_flags}",
                },
            )
        return 401, "text/html; charset=utf-8", render_login_page(site_title, error="Invalid username or password.", redirect_to=redirect_to, allow_remember=allow_remember), {}

    msg = ""
    if query.get("loggedout") == "true":
        msg = "You are now signed out."
    elif query.get("unsaved") == "true":
        msg = "Saved login and browser sessions have been cleared (unsaved)."
    return (
        200,
        "text/html; charset=utf-8",
        render_login_page(
            site_title,
            message=msg,
            redirect_to=query.get("redirect_to", "/ws-admin/"),
            allow_remember=allow_remember,
            active_user=current_user,
        ),
        {},
    )
