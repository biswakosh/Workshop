"""
Workshop Mailer Transport (`ws_includes/mailer/class_ws_mailer.py`).
Python equivalent of `wp-includes/PHPMailer/PHPMailer.php`.
"""

from email.message import EmailMessage
import os
import smtplib


class WS_Mailer:
    """Workshop SMTP / Local Mail Transport."""

    def __init__(self, exceptions: bool = False) -> None:
        self.exceptions = exceptions
        self.From = "noreply@workshop-cms.org"
        self.FromName = "Workshop CMS"
        self.Subject = ""
        self.Body = ""
        self.AltBody = ""
        self.Host = os.environ.get("WS_SMTP_HOST", "localhost")
        self.Port = int(os.environ.get("WS_SMTP_PORT", "25"))
        self.Username = os.environ.get("WS_SMTP_USER", "")
        self.Password = os.environ.get("WS_SMTP_PASS", "")
        self._to: list[str] = []

    def addAddress(self, address: str, name: str = "") -> None:
        self._to.append(address)

    def clearAddresses(self) -> None:
        self._to.clear()

    def send(self) -> bool:
        if not self._to:
            return False
        msg = EmailMessage()
        msg["Subject"] = self.Subject
        msg["From"] = f"{self.FromName} <{self.From}>"
        msg["To"] = ", ".join(self._to)
        msg.set_content(self.Body or self.AltBody)
        smtp_host = os.environ.get("WS_SMTP_HOST", "")
        if smtp_host:
            try:
                with smtplib.SMTP(smtp_host, self.Port, timeout=5) as server:
                    if self.Username and self.Password:
                        server.starttls()
                        server.login(self.Username, self.Password)
                    server.send_message(msg)
                return True
            except Exception:
                if self.exceptions:
                    raise
                return False
        print(f"[WS_Mailer] Simulated send to {self._to}: {self.Subject}")
        return True


PHPMailer = WS_Mailer
