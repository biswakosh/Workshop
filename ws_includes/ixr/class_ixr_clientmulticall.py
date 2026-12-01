"""IXR Client Multicall (`ws_includes/ixr/class_ixr_clientmulticall.py`)."""
from typing import Any
from ws_includes.ixr.class_ixr_client import IXR_Client


class IXR_ClientMulticall(IXR_Client):
    def __init__(self, server: str, path: str = "/", port: int = 80) -> None:
        super().__init__(server, path, port)
        self.calls: list[tuple[str, list[Any]]] = []

    def addCall(self, method_name: str, *args: Any) -> None:
        self.calls.append((method_name, list(args)))
