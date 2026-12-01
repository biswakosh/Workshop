"""
Workshop Media Metadata Inspector (`ws_includes/id3/getid3.py`).
Python equivalent of `wp-includes/ID3/getid3.php`.
"""

import mimetypes
from pathlib import Path
from typing import Any


class WS_GetID3:
    """Extracts basic metadata from uploaded media files (audio, video, images)."""

    def analyze(self, filename: str | Path) -> dict[str, Any]:
        p = Path(filename)
        info: dict[str, Any] = {
            "filename": p.name,
            "filesize": p.stat().st_size if p.is_file() else 0,
            "fileformat": p.suffix.lstrip(".").lower(),
            "mime_type": mimetypes.guess_type(str(p))[0] or "application/octet-stream",
            "tags": {},
        }
        if p.is_file() and info["fileformat"] == "mp3":
            try:
                data = p.read_bytes()
                if len(data) >= 128 and data[-128:-125] == b"TAG":
                    info["tags"]["id3v1"] = {
                        "title": data[-125:-95].decode("latin1", errors="ignore").strip("\x00 "),
                        "artist": data[-95:-65].decode("latin1", errors="ignore").strip("\x00 "),
                        "album": data[-65:-35].decode("latin1", errors="ignore").strip("\x00 "),
                    }
            except Exception:
                pass
        return info


getID3 = WS_GetID3
