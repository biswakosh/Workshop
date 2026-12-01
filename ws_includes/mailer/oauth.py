"""Mailer OAuth (`ws_includes/mailer/oauth.py`)."""
class OAuth:
    def __init__(self, options: dict | None = None) -> None:
        self.options = options or {}

    def getOauth64(self) -> str:
        return ""
