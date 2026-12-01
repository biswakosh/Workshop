"""POMO Streams (`ws_includes/pomo/streams.py`)."""
import io


class POMO_Reader:
    def __init__(self, data: bytes | str) -> None:
        raw = data.encode("utf-8") if isinstance(data, str) else data
        self.stream = io.BytesIO(raw)

    def read(self, length: int) -> bytes:
        return self.stream.read(length)

    def seek(self, pos: int) -> int:
        return self.stream.seek(pos)


class POMO_FileReader(POMO_Reader):
    def __init__(self, filename: str) -> None:
        with open(filename, "rb") as f:
            super().__init__(f.read())


class POMO_StringReader(POMO_Reader):
    pass
