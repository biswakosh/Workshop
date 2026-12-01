"""getID3 OGG Module (`ws_includes/id3/module_audio_ogg.py`)."""
class getid3_ogg:
    def analyze(self) -> dict:
        return {"fileformat": "ogg", "audio": {"dataformat": "ogg", "channels": 2, "sample_rate": 44100}}
