"""getID3 RIFF/WAV/AVI Module (`ws_includes/id3/module_audio_video_riff.py`)."""
class getid3_riff:
    def analyze(self) -> dict:
        return {"fileformat": "riff", "audio": {"dataformat": "wav", "channels": 2, "sample_rate": 44100}}
