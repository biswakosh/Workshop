"""
Workshop POP3 Mail Client (`ws_includes/class_pop3.py`).
Python equivalent of `wp-includes/class-pop3.php`.
"""

import poplib


class POP3:
    """Wrapper around Python standard library poplib for Mail-to-Post compatibility."""

    def __init__(self, server: str = "", timeout: int = 15) -> None:
        self.server = server
        self.timeout = timeout
        self.ERROR = ""
        self.conn: poplib.POP3 | None = None

    def connect(self, server: str, port: int = 110) -> bool:
        try:
            self.conn = poplib.POP3(server, port, timeout=self.timeout)
            return True
        except Exception as exc:
            self.ERROR = str(exc)
            return False

    def quit(self) -> bool:
        if self.conn:
            try:
                self.conn.quit()
            except Exception:
                pass
        return True
