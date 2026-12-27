import os
from pathlib import Path
import subprocess
import sys
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["TEMP"] = os.environ["TMP"] = str(ROOT / "temp")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from app.config import configure_paths
configure_paths()

from app.core.process import executable


def create_video(path, duration=6, audio=True, bursts=False):
    args = [executable("ffmpeg"), "-hide_banner", "-v", "error", "-nostdin", "-n",
            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=12"]
    if audio:
        signal = "0.015*sin(2*PI*440*t)"
        if bursts:
            signal += "+0.65*sin(2*PI*880*t)*(between(t,0.25,0.75)+between(t,39,39.5)+between(t,40,40.5)+between(t,79,79.7))"
        args += ["-f", "lavfi", "-i", f"aevalsrc={signal}:s=16000", "-c:a", "aac"]
    args += ["-t", str(duration), "-c:v", "libx264", "-preset", "ultrafast", "-g", "24", "-pix_fmt", "yuv420p", str(path)]
    # Escapa las comas de expresiones dentro del filtro lavfi.
    if bursts:
        index = args.index(next(x for x in args if x.startswith("aevalsrc=")))
        args[index] = args[index].replace(",", "\\,")
    subprocess.run(args, check=True, capture_output=True, timeout=45)
    return path


@pytest.fixture(scope="session")
def clips(tmp_path_factory):
    folder = tmp_path_factory.mktemp("grabación ñ # [pruebas]")
    return {
        "short": create_video(folder / "corto ñ # [1].mp4"),
        "silent": create_video(folder / "sin audio.mov", audio=False),
        "bursts": create_video(folder / "eventos cercanos.mkv", duration=80, bursts=True),
    }


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    yield app
