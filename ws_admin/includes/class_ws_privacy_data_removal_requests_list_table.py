"""Workshop List Table: WS_Privacy_Data_Removal_Requests_List_Table (`ws_admin/includes/class_ws_privacy_data_removal_requests_list_table.py`)."""

from ws_admin.includes.class_ws_list_table import WS_List_Table


class WS_Privacy_Data_Removal_Requests_List_Table(WS_List_Table):
    def __init__(self) -> None:
        super().__init__({"singular": "request", "plural": "requests"})
