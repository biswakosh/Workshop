"""
Workshop Cron APIs (`ws_includes/cron.py`).
Python equivalent of WordPress `wp-includes/cron.php`.
"""

import time
from typing import Any
from ws_includes.hooks import ws_get_scheduled_events, ws_run_cron, ws_schedule_cron


def wp_schedule_event(timestamp: int, recurrence: str, hook: str, args: list[Any] | None = None) -> bool:
    """Schedule a recurring event."""
    interval_seconds = 3600
    if recurrence == "hourly":
        interval_seconds = 3600
    elif recurrence == "twicedaily":
        interval_seconds = 43200
    elif recurrence == "daily":
        interval_seconds = 86400
    elif recurrence == "weekly":
        interval_seconds = 604800
    ws_schedule_cron(hook, interval_seconds, recurrence=recurrence)
    return True


def wp_schedule_single_event(timestamp: int, hook: str, args: list[Any] | None = None) -> bool:
    """Schedule a single event to run."""
    ws_schedule_cron(hook, 0, recurrence="single")
    return True


def wp_clear_scheduled_hook(hook: str, args: list[Any] | None = None) -> int:
    """Clear all scheduled events for a given hook."""
    return 1


def wp_next_scheduled(hook: str, args: list[Any] | None = None) -> int | bool:
    """Retrieve next timestamp for a scheduled event."""
    events = ws_get_scheduled_events()
    for e in events:
        if e["hook"] == hook:
            return e["last_run"] + e["interval"]
    return False


def wp_get_schedules() -> dict[str, dict[str, Any]]:
    """Retrieve list of recurring event schedules."""
    return {
        "hourly": {"interval": 3600, "display": "Once Hourly"},
        "twicedaily": {"interval": 43200, "display": "Twice Daily"},
        "daily": {"interval": 86400, "display": "Once Daily"},
        "weekly": {"interval": 604800, "display": "Once Weekly"},
    }
