"""
Workshop Account & Site Activation (`ws_activate.py`).
Python equivalent of WordPress `wp-activate.php`.

Confirms that the activation key that is sent in an email after a user signs
up for a new Workshop account matches the key in `ws_users` and activates it.
"""

from typing import Any
import ws_config
from ws_admin.templates import render_login_page
from ws_includes.db import get_option, wsdb
from ws_includes.formatting import esc_html
from ws_includes.hooks import do_action


def handle_activate(method: str, query: dict[str, str], form: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
    site_title = str(get_option("blogname", "Workshop"))
    key = str(query.get("key") or form.get("key") or "").strip()

    do_action("activate_header")

    if not key:
        html_body = render_login_page(
            site_title,
            error="An activation key is required. Please check your activation link or enter your key below.",
            mode="login",
        )
        # Replace form with activation key input screen
        form_block = f"""
        <div style="text-align:center;margin-bottom:12px;">
          <p style="font-size:13px;color:#475569;">Enter your Workshop activation key to activate your account.</p>
        </div>
        <form method="get" action="/ws-activate">
          <label for="act_key">Activation Key</label>
          <input id="act_key" type="text" name="key" placeholder="Enter activation key..." required />
          <button type="submit" class="btn-primary">Activate Account</button>
        </form>
        """
        return 200, "text/html; charset=utf-8", _render_activate_page(site_title, form_block), {}

    p = ws_config.WS_TABLE_PREFIX
    user = wsdb.get_row(f"SELECT ID, user_login, user_email FROM {p}users WHERE user_activation_key = ? LIMIT 1", (key,))
    if not user:
        return (
            200,
            "text/html; charset=utf-8",
            render_login_page(site_title, error="Invalid or already-used activation key.", mode="login"),
            {},
        )

    wsdb.execute(f"UPDATE {p}users SET user_status = 0, user_activation_key = '' WHERE ID = ?", (user["ID"],))
    do_action("ws_activate_user", user["ID"])

    return (
        200,
        "text/html; charset=utf-8",
        render_login_page(
            site_title,
            message=f"Account '{user['user_login']}' is now active! You can sign in below.",
            mode="login",
        ),
        {},
    )


def _render_activate_page(site_title: str, inner_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Activate Account ‹ {esc_html(site_title)} — Workshop</title>
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600&family=Plus+Jakarta+Sans:wght@700;800&display=swap" rel="stylesheet" />
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center; background: #f1f5f9; font-family: 'DM Sans', system-ui, sans-serif; color: #0f172a; padding: 24px; }}
    .box {{ width: 100%; max-width: 410px; background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 28px 26px; }}
    label {{ display: block; font-size: 13px; font-weight: 600; margin-bottom: 6px; }}
    input {{ width: 100%; padding: 9px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font: inherit; margin-bottom: 14px; }}
    .btn-primary {{ width: 100%; padding: 10px 16px; border: none; border-radius: 6px; background: #b45309; color: #fff; font: inherit; font-weight: 600; cursor: pointer; }}
  </style>
</head>
<body>
  <div class="box">
    <h1 style="font-family:'Plus Jakarta Sans',sans-serif;font-size:20px;margin:0 0 8px;text-align:center;">Activate Workshop Account</h1>
    {inner_html}
    <p style="text-align:center;margin:16px 0 0;font-size:13px;"><a href="/" style="color:#475569;text-decoration:none;">← Back to {esc_html(site_title)}</a></p>
  </div>
</body>
</html>"""
