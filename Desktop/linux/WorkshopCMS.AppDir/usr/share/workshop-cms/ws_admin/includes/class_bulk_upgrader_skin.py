"""Workshop Bulk Upgrader Skin (`ws_admin/includes/class_bulk_upgrader_skin.py`)."""
from ws_admin.includes.class_ws_upgrader import WS_Upgrader_Skin


class Bulk_Upgrader_Skin(WS_Upgrader_Skin):
    def __init__(self, args: dict | None = None) -> None:
        super().__init__(args)
        self.in_loop = False


WP_Bulk_Upgrader_Skin = Bulk_Upgrader_Skin
