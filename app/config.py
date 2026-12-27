import os
from pathlib import Path
import sys
import tempfile


def configure_paths():
    default = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    root = Path(os.environ.get("CLIPPER_HOME", default)).resolve()
    for name in ("temp", "exports", "projects", "recordings"):
        (root / name).mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = os.environ["TMP"] = str(root / "temp")
    os.environ["XDG_CACHE_HOME"] = str(root / "temp" / "cache")
    # En esta versión priorizamos la ruta de CPU estable frente al descubrimiento de GPU.
    os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES", ",")
    os.environ.setdefault("QT_FFMPEG_ENCODING_HW_DEVICE_TYPES", ",")
    tempfile.tempdir = str(root / "temp")
    return root
