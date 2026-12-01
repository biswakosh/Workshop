"""
Workshop XML-RPC Server & Message Parser (`ws_includes/ixr/server.py`).
Python equivalent of `wp-includes/IXR/class-IXR-server.php`.
"""

import xml.etree.ElementTree as ET
from typing import Any, Callable


class IXR_Message:
    def __init__(self, xml_data: str = "") -> None:
        self.method_name = ""
        self.params: list[Any] = []
        if xml_data:
            self.parse(xml_data)

    def parse(self, xml_data: str) -> bool:
        try:
            root = ET.fromstring(xml_data)
            mn = root.find("methodName")
            if mn is not None and mn.text:
                self.method_name = mn.text.strip()
            self.params = [p.text or "" for p in root.findall(".//params/param/value/*")]
            return True
        except Exception:
            return False


class IXR_Server:
    def __init__(self, callbacks: dict[str, Callable[..., Any]] | None = None) -> None:
        self.callbacks = dict(callbacks or {})

    def call(self, method_name: str, params: list[Any]) -> Any:
        cb = self.callbacks.get(method_name)
        if not cb:
            return {"faultCode": -32601, "faultString": f"Method {method_name} not found."}
        return cb(*params)
