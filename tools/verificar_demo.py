"""Prueba visible del motor: crea un proyecto y dos exportaciones de la demo."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.config import configure_paths
from app.core.audio import analyze_audio
from app.core.detection import detect_candidates
from app.core.export import export_clip
from app.core.media import probe
from app.core.models import DetectionSettings, Project
from app.core.projects import load_project, save_project


def main():
    root = configure_paths()
    media = probe(root / "recordings" / "demo_reacciones.mkv")
    settings = DetectionSettings()
    audio = media.audio_tracks[0].index
    candidates = detect_candidates(analyze_audio(media, settings, audio_index=audio), media.duration, settings)
    assert len(candidates) == 3, "La demo debe producir tres candidatos."
    candidates[0].status = "aceptado"
    project_path = root / "projects" / "demo_revision.json"
    if not project_path.exists():
        save_project(Project(media, candidates, settings, audio), project_path)
    assert len(load_project(project_path)[0].candidates) == 3
    for candidate, mode, extension in ((candidates[0], "preciso", ".mp4"), (candidates[1], "rapido", ".mkv")):
        destination = root / "exports" / f"demo_{mode}{extension}"
        if not destination.exists():
            export_clip(media, candidate, destination, mode, audio_index=audio)
        result = probe(destination)
        assert result.width == media.width and result.audio_tracks
        print(f"{destination.name}: {result.duration:.3f} s; {result.codec}; {destination.stat().st_size} bytes")
    print(f"Verificado: {len(candidates)} candidatos. Proyecto: {project_path}")


if __name__ == "__main__":
    main()
