"""
Workshop Cron Daemon Runner (`ws_cron.py`).
Python equivalent of WordPress `wp-cron.php`.

A pseudo-cron system for executing scheduled Workshop background tasks.
"""

import json
from ws_includes.hooks import ws_run_cron


def handle_cron(query: dict[str, str]) -> tuple[int, str, str, dict[str, str]]:
    hook = str(query.get("hook", "")).strip()
    executed = ws_run_cron(force_hook=hook)
    return 200, "application/json; charset=utf-8", json.dumps({"status": "ok", "executed": executed}), {}
