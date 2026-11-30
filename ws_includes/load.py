"""
Workshop Load & Execution Helpers (`ws_includes/load.py`).
Python equivalent of WordPress `wp-includes/load.php`.
"""

import time
from typing import Any

_timer_start: float = time.time()


def timer_start() -> None:
    """Start the Workshop page execution timer."""
    global _timer_start
    _timer_start = time.time()


def timer_stop(display: bool = False, precision: int = 3) -> str:
    """Stop or read the Workshop page execution timer."""
    elapsed = time.time() - _timer_start
    res = f"{elapsed:.{precision}f}"
    if display:
        print(res)
    return res


def ws_die(message: str = "", title: str = "", response: int = 500) -> tuple[int, str, str, dict[str, str]]:
    """Terminate request processing with a friendly Workshop error page."""
    html_title = title or "Workshop Error"
    body = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{html_title} — Workshop CMS</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f8fafc; color: #0f172a; margin: 40px auto; max-width: 650px; padding: 24px; line-height: 1.6; }}
    h1 {{ font-size: 20px; border-bottom: 1px solid #e2e8f0; padding-bottom: 12px; }}
    .box {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }}
    a {{ color: #b45309; text-decoration: none; font-weight: 500; }}
  </style>
</head>
<body>
  <div class="box">
    <h1>{html_title}</h1>
    <p>{message}</p>
    <p><a href="javascript:history.back()">&laquo; Back</a> | <a href="/ws-admin/">Workshop Admin</a></p>
  </div>
</body>
</html>"""
    return response, "text/html; charset=utf-8", body, {}


# WordPress alias
wp_die = ws_die


def is_ssl(headers: dict[str, str] | None = None) -> bool:
    """Determine if SSL / HTTPS is used in the current request."""
    if not headers:
        return False
    if headers.get("x-forwarded-proto", "").lower() == "https":
        return True
    if headers.get("https", "").lower() in ("1", "on"):
        return True
    return False


def is_admin(path: str = "") -> bool:
    """Check if current route or context is inside admin dashboard."""
    return path.startswith("/ws-admin") or path.startswith("/wp-admin")


def is_multisite() -> bool:
    """Multisite support flag."""
    return False


def wp_is_mobile(user_agent: str = "") -> bool:
    """Detect mobile user agents."""
    ua = user_agent.lower()
    return any(k in ua for k in ("mobile", "android", "iphone", "ipad", "ipod", "windows phone"))
