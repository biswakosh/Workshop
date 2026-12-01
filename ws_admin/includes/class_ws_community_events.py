"""Community Events API (`ws_admin/includes/class_ws_community_events.py`)."""
from typing import Any


class WS_Community_Events:
    def __init__(self, user_id: int = 1, user_location: dict | None = None) -> None:
        self.user_id = user_id
        self.user_location = user_location or {}

    def get_events(self) -> dict[str, Any]:
        return {"location": self.user_location, "events": []}


WP_Community_Events = WS_Community_Events
