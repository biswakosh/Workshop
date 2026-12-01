"""Workshop ID3 Package (`ws_includes/id3/__init__.py`)."""
from ws_includes.id3.getid3 import getID3
from ws_includes.id3.getid3_lib import getid3_lib
from ws_includes.id3.module_audio_flac import getid3_flac
from ws_includes.id3.module_audio_mp3 import getid3_mp3
from ws_includes.id3.module_audio_ogg import getid3_ogg
from ws_includes.id3.module_audio_video_quicktime import getid3_quicktime
from ws_includes.id3.module_audio_video_riff import getid3_riff
from ws_includes.id3.module_tag_id3v1 import getid3_id3v1
from ws_includes.id3.module_tag_id3v2 import getid3_id3v2

__all__ = [
    "getID3",
    "getid3_lib",
    "getid3_mp3",
    "getid3_ogg",
    "getid3_flac",
    "getid3_quicktime",
    "getid3_riff",
    "getid3_id3v1",
    "getid3_id3v2",
]
