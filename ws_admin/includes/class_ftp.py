"""FTP Base Abstraction (`ws_admin/includes/class_ftp.py`)."""
import ftplib


class ftp:
    def __init__(self) -> None:
        self.client: ftplib.FTP | None = None

    def connect(self, host: str = "localhost", port: int = 21, timeout: int = 30) -> bool:
        try:
            self.client = ftplib.FTP()
            self.client.connect(host, port, timeout=timeout)
            return True
        except Exception:
            return False

    def quit(self) -> None:
        if self.client:
            try:
                self.client.quit()
            except Exception:
                pass


WP_ftp = ftp
