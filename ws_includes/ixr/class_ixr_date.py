"""IXR Date Container (`ws_includes/ixr/class_ixr_date.py`)."""
import datetime


class IXR_Date:
    def __init__(self, dt: datetime.datetime | None = None) -> None:
        self.date = dt or datetime.datetime.now(datetime.timezone.utc)

    def getXml(self) -> str:
        iso = self.date.strftime("%Y%m%dT%H:%M:%S")
        return f"<dateTime.iso8601>{iso}</dateTime.iso8601>"
