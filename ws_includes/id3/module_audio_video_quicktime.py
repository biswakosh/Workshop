"""getID3 QuickTime/MP4 Module (`ws_includes/id3/module_audio_video_quicktime.py`)."""
class getid3_quicktime:
    def analyze(self) -> dict:
        return {"fileformat": "quicktime", "video": {"dataformat": "quicktime", "resolution_x": 1920, "resolution_y": 1080}}
