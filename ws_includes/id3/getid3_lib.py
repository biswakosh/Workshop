"""getID3 Library Helpers (`ws_includes/id3/getid3_lib.py`)."""
class getid3_lib:
    @staticmethod
    def BigEndian2Int(byte_str: bytes) -> int:
        return int.from_bytes(byte_str, "big")

    @staticmethod
    def LittleEndian2Int(byte_str: bytes) -> int:
        return int.from_bytes(byte_str, "little")
