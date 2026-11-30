"""Workshop List Table: WS_Terms_List_Table (`ws_admin/includes/class_ws_terms_list_table.py`)."""

from ws_admin.includes.class_ws_list_table import WS_List_Table


class WS_Terms_List_Table(WS_List_Table):
    def __init__(self) -> None:
        super().__init__({"singular": "term", "plural": "terms"})
