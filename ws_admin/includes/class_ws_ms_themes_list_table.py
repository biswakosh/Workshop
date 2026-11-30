"""Workshop List Table: WS_MS_Themes_List_Table (`ws_admin/includes/class_ws_ms_themes_list_table.py`)."""

from ws_admin.includes.class_ws_list_table import WS_List_Table


class WS_MS_Themes_List_Table(WS_List_Table):
    def __init__(self) -> None:
        super().__init__({"singular": "theme", "plural": "themes"})
