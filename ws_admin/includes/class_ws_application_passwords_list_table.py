"""Application Passwords List Table (`ws_admin/includes/class_ws_application_passwords_list_table.py`)."""
from typing import Any
from ws_admin.includes.class_ws_list_table import WS_List_Table
from ws_includes.auth import list_application_passwords


class WS_Application_Passwords_List_Table(WS_List_Table):
    def __init__(self, user_id: int = 1) -> None:
        super().__init__({"singular": "application_password", "plural": "application_passwords", "ajax": True})
        self.user_id = user_id

    def get_columns(self) -> dict[str, str]:
        return {"name": "Name", "created": "Created", "last_used": "Last Used", "revoke": "Revoke"}

    def prepare_items(self) -> None:
        self.items = list_application_passwords(self.user_id)


WP_Application_Passwords_List_Table = WS_Application_Passwords_List_Table
