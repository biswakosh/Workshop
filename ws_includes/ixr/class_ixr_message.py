"""IXR Message Parser (`ws_includes/ixr/class_ixr_message.py`)."""
import xml.etree.ElementTree as ET
from typing import Any


class IXR_Message:
    def __init__(self, message_xml: str) -> None:
        self.message = message_xml
        self.methodName: str = ""
        self.params: list[Any] = []
        self.parse()

    def parse(self) -> bool:
        try:
            root = ET.fromstring(self.message)
            mn = root.find("methodName")
            if mn is not None and mn.text:
                self.methodName = mn.text
            return True
        except Exception:
            return False
