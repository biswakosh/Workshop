"""IXR Client (`ws_includes/ixr/class_ixr_client.py`)."""
import xmlrpc.client
from typing import Any


class IXR_Client:
    def __init__(self, server: str, path: str = "/", port: int = 80, timeout: int = 15) -> None:
        scheme = "https" if port == 443 else "http"
        self.url = server if server.startswith("http") else f"{scheme}://{server}:{port}{path}"
        self.response: Any = None
        self.error: Any = None

    def query(self, method: str, *args: Any) -> bool:
        try:
            proxy = xmlrpc.client.ServerProxy(self.url)
            self.response = getattr(proxy, method)(*args)
            return True
        except Exception as exc:
            self.error = str(exc)
            return False
