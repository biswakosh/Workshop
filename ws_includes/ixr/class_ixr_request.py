"""IXR Request Container (`ws_includes/ixr/class_ixr_request.py`)."""
from typing import Any
from ws_includes.ixr.class_ixr_value import IXR_Value


class IXR_Request:
    def __init__(self, method: str, args: list[Any]) -> None:
        self.method = method
        self.args = list(args)

    def getXml(self) -> str:
        params = "".join(f"<param>{IXR_Value(a).getXml()}</param>" for a in self.args)
        return f"<?xml version='1.0'?><methodCall><methodName>{self.method}</methodName><params>{params}</params></methodCall>"
