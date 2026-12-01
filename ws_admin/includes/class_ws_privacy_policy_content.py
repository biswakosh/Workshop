"""Privacy Policy Content Provider (`ws_admin/includes/class_ws_privacy_policy_content.py`)."""


class WS_Privacy_Policy_Content:
    @staticmethod
    def get_suggested_policy_text() -> str:
        return "<h2>Who we are</h2><p>Our website address is: http://localhost:3000.</p>"


WP_Privacy_Policy_Content = WS_Privacy_Policy_Content
