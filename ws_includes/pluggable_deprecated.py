"""
Workshop Deprecated Pluggable Functions (`ws_includes/pluggable_deprecated.py`).
Python equivalent of `wp-includes/pluggable-deprecated.php`.
"""

from ws_includes.auth import create_session, destroy_session


def set_current_user(user_id: int) -> None:
    from ws_includes.user import set_current_user as _set

    _set(user_id)


def wp_setcookie(user_id: int) -> str:
    return create_session(user_id)


def wp_clearcookie(session_id: str = "") -> None:
    if session_id:
        destroy_session(session_id)
