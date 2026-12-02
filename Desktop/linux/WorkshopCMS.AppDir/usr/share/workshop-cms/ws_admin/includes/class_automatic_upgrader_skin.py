"""Workshop Automatic Upgrader Skin (`ws_admin/includes/class_automatic_upgrader_skin.py`)."""
from ws_admin.includes.class_ws_upgrader import WS_Upgrader_Skin


class Automatic_Upgrader_Skin(WS_Upgrader_Skin):
    def request_filesystem_credentials(self, error: bool = False, context: str = "", allow_relaxed_file_ownership: bool = False) -> bool:
        return True


WP_Automatic_Upgrader_Skin = Automatic_Upgrader_Skin
