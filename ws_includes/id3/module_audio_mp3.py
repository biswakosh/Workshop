"""getID3 MP3 Module (`ws_includes/id3/module_audio_mp3.py`)."""
class getid3_mp3:
    def analyze(self) -> dict:
        return {"fileformat": "mp3", "audio": {"dataformat": "mp3", "channels": 2, "sample_rate": 44100}}
