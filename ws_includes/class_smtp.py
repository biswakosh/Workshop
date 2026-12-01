"""
Workshop SMTP Transport (`ws_includes/class_smtp.py`).
Python equivalent of `wp-includes/class-smtp.php`.
"""

import smtplib


class SMTP:
    """Wrapper around Python smtplib for Workshop mail compatibility."""

    def __init__(self) -> None:
        self.client: smtplib.SMTP | None = None
        self.error: str = ""

    def connect(self, host: str, port: int = 25, timeout: int = 30) -> bool:
        try:
            self.client = smtplib.SMTP(host, port, timeout=timeout)
            return True
        except Exception as exc:
            self.error = str(exc)
            return False

    def quit(self) -> None:
        if self.client:
            try:
                self.client.quit()
            except Exception:
                pass
