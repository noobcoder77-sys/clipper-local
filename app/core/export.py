from pathlib import Path
import os
import uuid

from .process import CancelToken, MediaError, executable, run_stream


def export_clip(media, candidate, destination, mode="preciso", token=None, progress=None, audio_index=None):
    token = token or CancelToken()
    token.check()
    candidate.validate(media.duration)
    if mode not in ("rapido", "preciso"):
        raise ValueError("Modo de exportación desconocido.")
    destination = Path(destination).resolve()
    if destination == Path(media.path).resolve() or destination.exists():
        raise FileExistsError(f"El archivo ya existe; elige otro nombre: {destination}")
    if destination.suffix.lower() not in (".mp4", ".mkv"):
        raise ValueError("La exportación debe ser MP4 o MKV.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(f".clipper-{uuid.uuid4().hex}.part{destination.suffix}")
    length = candidate.end - candidate.start
    args = [executable("ffmpeg"), "-hide_banner", "-v", "error", "-nostdin", "-n", "-xerror",
            "-ss", f"{candidate.start:.6f}", "-i", media.path, "-t", f"{length:.6f}", "-map", "0:V:0"]
    if audio_index is not None and audio_index not in [t.index for t in media.audio_tracks]:
        raise MediaError("La pista de audio seleccionada no existe.")
    args += ["-map", f"0:{audio_index}" if audio_index is not None else "0:a?"]
    if mode == "rapido":
        args += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
    else:
        args += ["-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-threads", "4", "-c:a", "aac", "-b:a", "192k"]
    if destination.suffix.lower() == ".mp4":
        args += ["-movflags", "+faststart"]
    args += ["-progress", "pipe:1", "-nostats", str(partial)]
    pending = ""

    def consume(chunk):
        nonlocal pending
        pending += chunk.decode("ascii", errors="replace")
        while "\n" in pending:
            line, pending = pending.split("\n", 1)
            if line.startswith("out_time_us=") and progress:
                try:
                    progress(min(99, max(0, int(int(line.split("=", 1)[1]) / 1e6 / length * 100))), "Exportando clip…")
                except ValueError:
                    pass
    try:
        run_stream(args, token, consume)
        token.check()
        if not partial.is_file() or partial.stat().st_size == 0:
            raise MediaError("FFmpeg no generó un clip válido.")
        # En Windows rename es atómico y falla si el destino existe (POSIX lo reemplaza).
        if os.name == "nt":
            os.rename(partial, destination)
        else:
            os.link(partial, destination)
        if progress:
            progress(100, f"Exportado: {destination.name}")
        return destination
    finally:
        partial.unlink(missing_ok=True)
