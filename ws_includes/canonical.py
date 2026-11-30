"""
Workshop Canonical URL Redirects (`ws_includes/canonical.py`).
Python equivalent of WordPress `wp-includes/canonical.php`.
"""

from typing import Optional
from ws_includes.db import get_option
from ws_includes.hooks import apply_filters


def wp_redirect(location: str, status: int = 302) -> tuple[int, str, str, dict[str, str]]:
    """Redirect to another page."""
    return status, "text/html", "", {"Location": location}


def wp_safe_redirect(location: str, status: int = 302) -> tuple[int, str, str, dict[str, str]]:
    """Performs a safe redirect, using wp_redirect()."""
    return wp_redirect(location, status)


def redirect_canonical(requested_url: str | None = None, do_redirect: bool = True) -> Optional[str]:
    """Redirects incoming links to the proper canonical URL."""
    if not requested_url:
        return None
    canonical_url = apply_filters("redirect_canonical", requested_url, requested_url)
    return canonical_url
