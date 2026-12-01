"""
Workshop Recovery Mode Link Service (`ws_includes/class_ws_recovery_mode_link_service.py`).
Python equivalent of `wp-includes/class-wp-recovery-mode-link-service.php`.
"""

from ws_includes.class_ws_recovery_mode_cookie_service import WS_Recovery_Mode_Cookie_Service
from ws_includes.class_ws_recovery_mode_key_service import WS_Recovery_Mode_Key_Service
from ws_includes.link_template import site_url


class WS_Recovery_Mode_Link_Service:
    """Builds and handles recovery mode magic login links."""

    def __init__(
        self,
        cookie_service: WS_Recovery_Mode_Cookie_Service | None = None,
        key_service: WS_Recovery_Mode_Key_Service | None = None,
    ) -> None:
        self.cookie_service = cookie_service or WS_Recovery_Mode_Cookie_Service()
        self.key_service = key_service or WS_Recovery_Mode_Key_Service()

    def generate_url(self) -> str:
        token = self.key_service.generate_recovery_mode_token()
        key = self.key_service.generate_and_store_recovery_mode_key(token)
        return site_url(f"/ws-login?action=enter_recovery_mode&rm_token={token}&rm_key={key}")


WP_Recovery_Mode_Link_Service = WS_Recovery_Mode_Link_Service
