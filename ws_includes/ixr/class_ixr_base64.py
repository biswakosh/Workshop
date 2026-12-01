"""IXR Base64 Container (`ws_includes/ixr/class_ixr_base64.py`)."""
import base64


class IXR_Base64:
    def __init__(self, data: bytes | str) -> None:
        self.data = data.encode("utf-8") if isinstance(data, str) else data

    def getXml(self) -> str:
        b64 = base64.b64encode(self.data).decode("ascii")
        return f"<base64>{b64}</base64>"
