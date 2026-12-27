"""Decodifica únicamente audio a 16 kHz; conserva sólo un nivel RMS por ventana."""
from array import array
from dataclasses import dataclass
import numpy as np

from .process import MediaError, executable, run_stream


@dataclass
class AudioEnvelope:
    db: np.ndarray
    window: float
    duration: float


def analyze_audio(media, settings, token=None, progress=None, audio_index=None):
    settings.validate()
    if not media.audio_tracks:
        raise MediaError("Este video no tiene pistas de audio. Puedes crear un segmento manual.")
    index = media.audio_tracks[0].index if audio_index is None else audio_index
    if index not in [t.index for t in media.audio_tracks]:
        raise MediaError("La pista de audio seleccionada no existe.")
    rate, channels = 16000, 2
    frames_per_window = round(settings.window * rate)
    size = frames_per_window * channels * 4
    buffer = bytearray()
    levels = array("f")
    total_frames = 0
    last_percent = -1

    def level(raw):
        nonlocal total_frames
        values = np.frombuffer(raw, dtype="<f4").reshape(-1, channels)
        # Canal más intenso: evita cancelar señales estéreo de fase opuesta.
        rms = float(np.sqrt(np.mean(values.astype(np.float64) ** 2, axis=0)).max())
        levels.append(20 * np.log10(max(rms, 1e-6)))
        total_frames += len(values)

    def consume(chunk):
        nonlocal last_percent
        buffer.extend(chunk)
        while len(buffer) >= size:
            level(bytes(buffer[:size]))
            del buffer[:size]
        percent = min(99, int(total_frames / rate / media.duration * 100))
        if progress and percent != last_percent:
            progress(percent, "Analizando niveles de audio…")
            last_percent = percent

    run_stream([executable("ffmpeg"), "-hide_banner", "-v", "error", "-nostdin", "-xerror", "-i", media.path,
                "-map", f"0:{index}", "-vn", "-sn", "-dn", "-af", "aresample=16000:async=1:first_pts=0",
                "-ac", str(channels), "-ar", str(rate),
                "-c:a", "pcm_f32le", "-f", "f32le", "pipe:1"], token, consume)
    if buffer:
        complete = len(buffer) // (channels * 4) * channels * 4
        if complete:
            level(bytes(buffer[:complete]))
    if not levels:
        raise MediaError("No se pudieron decodificar muestras de audio.")
    if progress:
        progress(100, "Audio analizado.")
    return AudioEnvelope(np.asarray(levels, dtype=np.float32), frames_per_window / rate, total_frames / rate)
