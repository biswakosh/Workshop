"""Workshop Plugin Upgrader (`ws_admin/includes/class_plugin_upgrader.py`)."""
from ws_admin.includes.class_ws_upgrader import WS_Upgrader


class Plugin_Upgrader(WS_Upgrader):
    def upgrade(self, plugin: str, args: dict | None = None) -> bool:
        return True


WP_Plugin_Upgrader = Plugin_Upgrader
