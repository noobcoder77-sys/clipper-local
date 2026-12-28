from dataclasses import asdict
import json
import os
from pathlib import Path
import uuid

from app.identity import DISPLAY_NAME
from .models import AudioTrack, Candidate, DetectionSettings, MediaInfo, Project


def save_project(project, path, overwrite=False):
    path = Path(path).resolve()
    if path == Path(project.media.path).resolve():
        raise ValueError("El proyecto no puede reemplazar la grabación original.")
    project.settings.validate()
    for c in project.candidates:
        c.validate(project.media.duration)
    media = asdict(project.media)
    try:
        media["path"] = os.path.relpath(project.media.path, path.parent)
    except ValueError:  # Volúmenes distintos en Windows.
        pass
    source = Path(project.media.path)
    signature = {"size": source.stat().st_size, "mtime_ns": source.stat().st_mtime_ns} if source.is_file() else None
    data = {"version": 1, "media": media, "candidates": [asdict(c) for c in project.candidates],
            "settings": asdict(project.settings), "audio_index": project.audio_index, "source_signature": signature}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".clipper-{uuid.uuid4().hex}.json.tmp")
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        if overwrite:
            os.replace(temporary, path)
        elif os.name == "nt":
            os.rename(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def load_project(path):
    path = Path(path).resolve()
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("El proyecto es demasiado grande.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["version"] != 1:
            raise ValueError("Versión de proyecto no compatible.")
        media = data["media"]
        media["path"] = str((path.parent / media["path"]).resolve())
        media["audio_tracks"] = [AudioTrack(**t) for t in media["audio_tracks"]]
        project = Project(MediaInfo(**media), [Candidate(**c) for c in data["candidates"]],
                          DetectionSettings(**data["settings"]), data.get("audio_index"))
        import math
        if not math.isfinite(project.media.duration) or project.media.duration <= 0:
            raise ValueError("Duración inválida.")
        project.settings.validate()
        if len(project.candidates) > 10000 or len({c.id for c in project.candidates}) != len(project.candidates):
            raise ValueError("Lista de candidatos inválida.")
        for c in project.candidates:
            c.validate(project.media.duration)
        source = Path(project.media.path)
        signature = data.get("source_signature")
        changed = bool(signature and source.is_file() and
                       (signature["size"] != source.stat().st_size or signature["mtime_ns"] != source.stat().st_mtime_ns))
        return project, changed
    except (KeyError, TypeError, OverflowError, json.JSONDecodeError) as exc:
        raise ValueError(f"El archivo no es un proyecto {DISPLAY_NAME} válido.") from exc
