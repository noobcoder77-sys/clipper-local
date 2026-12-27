"""Genera una grabación pequeña y determinista dentro del proyecto."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.config import configure_paths
from app.core.process import executable, run_stream


def main():
    root = configure_paths()
    output = root / "recordings" / "demo_reacciones.mkv"
    if output.exists():
        print(f"La demo ya existe; no se sobrescribe: {output}")
        return
    expression = "0.015*sin(2*PI*440*t)+0.65*sin(2*PI*880*t)*(between(t,0.25,0.75)+between(t,39,39.5)+between(t,40,40.5)+between(t,79,79.7))"
    expression = expression.replace(",", "\\,")
    run_stream([executable("ffmpeg"), "-hide_banner", "-v", "error", "-nostdin", "-n", "-f", "lavfi",
                "-i", "testsrc2=size=640x360:rate=30", "-f", "lavfi", "-i", f"aevalsrc={expression}:s=16000",
                "-t", "80", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-g", "60",
                "-c:a", "aac", str(output)])
    print(f"Demo creada: {output}")


if __name__ == "__main__":
    main()
