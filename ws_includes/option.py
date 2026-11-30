"""
Workshop Option APIs (`ws_includes/option.py`).
Python equivalent of WordPress `wp-includes/option.php`.
"""

from typing import Any
from ws_includes.db import (
    delete_option as _delete_option,
    get_option as _get_option,
    update_option as _update_option,
)
from ws_includes.formatting import esc_attr, esc_html
from ws_includes.hooks import apply_filters


def get_option(option: str, default_val: Any = False) -> Any:
    """Retrieve option value based on name of option."""
    val = _get_option(option, default_val)
    return apply_filters(f"option_{option}", val, option)


def update_option(option: str, value: Any, autoload: str | None = None) -> bool:
    """Update the value of an option that was already added."""
    value = apply_filters(f"pre_update_option_{option}", value, option)
    _update_option(option, value)
    return True


def add_option(option: str, value: Any = "", deprecated: str = "", autoload: str = "yes") -> bool:
    """Add a new option."""
    return update_option(option, value, autoload)


def delete_option(option: str) -> bool:
    """Removes option by name."""
    _delete_option(option)
    return True


def form_option(option: str) -> None:
    """Print sanitized option value for HTML form inputs."""
    val = get_option(option)
    print(esc_attr(str(val)), end="")
