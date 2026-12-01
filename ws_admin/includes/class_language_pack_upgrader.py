"""Workshop Language Pack Upgrader (`ws_admin/includes/class_language_pack_upgrader.py`)."""
from ws_admin.includes.class_ws_upgrader import WS_Upgrader


class Language_Pack_Upgrader(WS_Upgrader):
    def upgrade(self, update: dict | None = None, args: dict | None = None) -> bool:
        return True


WP_Language_Pack_Upgrader = Language_Pack_Upgrader
