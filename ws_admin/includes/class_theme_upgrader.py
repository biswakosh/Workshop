"""Workshop Theme Upgrader (`ws_admin/includes/class_theme_upgrader.py`)."""
from ws_admin.includes.class_ws_upgrader import WS_Upgrader


class Theme_Upgrader(WS_Upgrader):
    def upgrade(self, theme: str, args: dict | None = None) -> bool:
        return True


WP_Theme_Upgrader = Theme_Upgrader
