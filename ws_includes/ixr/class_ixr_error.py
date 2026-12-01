"""IXR Error Container (`ws_includes/ixr/class_ixr_error.py`)."""
class IXR_Error:
    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message

    def getXml(self) -> str:
        return (
            f"<fault><value><struct>"
            f"<member><name>faultCode</name><value><int>{self.code}</int></value></member>"
            f"<member><name>faultString</name><value><string>{self.message}</string></value></member>"
            f"</struct></value></fault>"
        )
