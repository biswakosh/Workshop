"""
Workshop Signup & Registration Handler (`ws_signup.py`).
Python equivalent of WordPress `wp-signup.php`.
"""

import secrets
from typing import Any

import ws_config
from ws_admin.templates import render_login_page
from ws_includes.auth import hash_password, is_remember_login_allowed, validate_strong_password
from ws_includes.db import get_option, wsdb
from ws_includes.formatting import now_iso, slugify
from ws_includes.hooks import do_action


def handle_signup(method: str, query: dict[str, str], form: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    site_title = str(get_option("blogname", "Workshop"))
    allow_remember = is_remember_login_allowed()
    do_action("signup_header")

    if str(get_option("users_can_register", "0")) != "1":
        return (
            200,
            "text/html; charset=utf-8",
            render_login_page(
                site_title,
                error="Registration is currently disabled. Enable 'Anyone can register' under Settings → General.",
                mode="login",
                allow_remember=allow_remember,
            ),
            {},
        )

    if method == "POST":
        uname = str(form.get("user_login", "")).strip()
        email = str(form.get("user_email", "")).strip()
        pw = str(form.get("user_pass", ""))
        role = str(get_option("default_role", "subscriber"))
        if not uname or not email:
            return (
                400,
                "text/html; charset=utf-8",
                render_login_page(site_title, error="Username and email are required.", mode="register", allow_remember=allow_remember),
                {},
            )
        ok_pw, pw_msg = validate_strong_password(pw, uname)
        if not ok_pw:
            return (
                400,
                "text/html; charset=utf-8",
                render_login_page(site_title, error=pw_msg, mode="register", allow_remember=allow_remember),
                {},
            )
        p = ws_config.WS_TABLE_PREFIX
        act_key = secrets.token_hex(12)
        try:
            new_id = wsdb.execute(
                f"""
                INSERT INTO {p}users (
                    user_login, user_pass, user_nicename, user_email, user_registered,
                    user_activation_key, user_status, display_name, user_role
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (uname, hash_password(pw), slugify(uname), email, now_iso(), act_key, uname, role),
            )
            do_action("ws_register_new_user", new_id)
            return (
                200,
                "text/html; charset=utf-8",
                render_login_page(
                    site_title,
                    message=f"Registration complete! Activation link: /ws-activate?key={act_key} — or sign in below.",
                    mode="login",
                    allow_remember=allow_remember,
                ),
                {},
            )
        except Exception:
            return (
                400,
                "text/html; charset=utf-8",
                render_login_page(site_title, error="That username is already registered.", mode="register"),
                {},
            )

    return 200, "text/html; charset=utf-8", render_login_page(site_title, mode="register"), {}
