"""Workshop Core Upgrader (`ws_admin/includes/class_core_upgrader.py`)."""
from ws_admin.includes.class_ws_upgrader import WS_Upgrader


class Core_Upgrader(WS_Upgrader):
    def upgrade(self, current: dict | None = None, args: dict | None = None) -> bool:
        return True


WP_Core_Upgrader = Core_Upgrader
