from fractions import Fraction
import json
import math
from pathlib import Path

from .models import AudioTrack, MediaInfo
from .process import MediaError, capture, executable


def probe(path, token=None):
    path = Path(path).resolve()
    if not path.is_file():
        raise MediaError(f"No existe el archivo: {path}")
    data = json.loads(capture([executable("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", path], token))
    videos = [s for s in data.get("streams", []) if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")]
    if not videos:
        raise MediaError("El archivo no contiene una pista de video utilizable.")
    video = videos[0]
    try:
        duration = float(data.get("format", {}).get("duration") or video.get("duration", 0))
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        raise MediaError("No se pudo determinar una duración válida para la grabación.")
    try:
        fps = float(Fraction(video.get("avg_frame_rate", "0/1")))
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    tracks = [AudioTrack(s["index"], s.get("codec_name", "?"), int(s.get("channels", 0)),
                         int(s.get("sample_rate", 0)), s.get("tags", {}).get("language", "und"),
                         s.get("tags", {}).get("title", ""))
              for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    return MediaInfo(str(path), duration, video.get("width", 0), video.get("height", 0), fps, video.get("codec_name", "?"), tracks)
