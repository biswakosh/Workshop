"""Privacy Requests Table Base (`ws_admin/includes/class_ws_privacy_requests_table.py`)."""
from ws_admin.includes.class_ws_list_table import WS_List_Table


class WS_Privacy_Requests_Table(WS_List_Table):
    def get_columns(self) -> dict[str, str]:
        return {"requester": "Requester", "requested": "Requested", "status": "Status"}


WP_Privacy_Requests_Table = WS_Privacy_Requests_Table
