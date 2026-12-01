"""IXR Value Parser/Serializer (`ws_includes/ixr/class_ixr_value.py`)."""
from typing import Any


class IXR_Value:
    def __init__(self, data: Any, type_hint: str | None = None) -> None:
        self.data = data
        self.type = type_hint or type(data).__name__

    def getXml(self) -> str:
        if isinstance(self.data, bool):
            return f"<value><boolean>{1 if self.data else 0}</boolean></value>"
        elif isinstance(self.data, int):
            return f"<value><int>{self.data}</int></value>"
        elif isinstance(self.data, str):
            return f"<value><string>{self.data}</string></value>"
        return f"<value><string>{str(self.data)}</string></value>"
