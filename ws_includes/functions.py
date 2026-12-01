"""
Workshop Main General Functions (`ws_includes/functions.py`).
Python equivalent of `wp-includes/functions.php`.
"""

import json
from pathlib import Path
from typing import Any
from ws_includes.db import get_option, update_option, delete_option


def wp_parse_args(args: dict[str, Any] | str | None, defaults: dict[str, Any] | None = None) -> dict[str, Any]:
    """Merge user defined arguments into defaults array."""
    res = dict(defaults or {})
    if isinstance(args, dict):
        res.update(args)
    elif isinstance(args, str) and args:
        from urllib.parse import parse_qs
        for k, v in parse_qs(args).items():
            res[k] = v[0] if len(v) == 1 else v
    return res


ws_parse_args = wp_parse_args


def absint(maybeint: Any) -> int:
    try:
        return abs(int(maybeint))
    except Exception:
        return 0


def trailingslashit(value: str) -> str:
    return value.rstrip("/\\") + "/"


def untrailingslashit(value: str) -> str:
    return value.rstrip("/\\")


def wp_json_encode(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


def wp_mkdir_p(target: str | Path) -> bool:
    Path(target).mkdir(parents=True, exist_ok=True)
    return True


def size_format(bytes_num: int, decimals: int = 1) -> str:
    val = float(bytes_num)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0:
            return f"{val:.{decimals}f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{val:.{decimals}f} PB"
