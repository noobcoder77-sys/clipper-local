from dataclasses import dataclass, field
import math


@dataclass
class AudioTrack:
    index: int
    codec: str
    channels: int
    sample_rate: int
    language: str = "und"
    title: str = ""


@dataclass
class MediaInfo:
    path: str
    duration: float
    width: int
    height: int
    fps: float
    codec: str
    audio_tracks: list[AudioTrack] = field(default_factory=list)


@dataclass
class DetectionSettings:
    sensitivity: int = 50
    before: float = 15.0
    after: float = 10.0
    window: float = 0.25
    max_candidates: int = 100

    def validate(self):
        if not 1 <= self.sensitivity <= 100:
            raise ValueError("La sensibilidad debe estar entre 1 y 100.")
        if not all(math.isfinite(x) for x in (self.before, self.after, self.window)):
            raise ValueError("La configuración contiene tiempos inválidos.")
        if not (0 <= self.before <= 300 and 0 < self.after <= 300 and 0.05 <= self.window <= 2):
            raise ValueError("Los intervalos de análisis no son válidos.")
        if not 1 <= self.max_candidates <= 1000:
            raise ValueError("El límite de candidatos no es válido.")


@dataclass
class Candidate:
    id: int
    start: float
    end: float
    event: float
    score: float
    status: str = "pendiente"

    def validate(self, duration):
        if not all(math.isfinite(x) for x in (self.start, self.end, self.event, self.score)):
            raise ValueError("Un candidato contiene valores inválidos.")
        if not 0 <= self.start < self.end <= duration + 0.001:
            raise ValueError("El segmento debe estar dentro de la grabación y tener duración positiva.")
        if not 0 <= self.event <= duration or not 0 <= self.score <= 100:
            raise ValueError("El evento o la puntuación no es válido.")
        if self.status not in ("pendiente", "aceptado", "descartado"):
            raise ValueError("Estado de candidato desconocido.")


@dataclass
class Project:
    media: MediaInfo
    candidates: list[Candidate] = field(default_factory=list)
    settings: DetectionSettings = field(default_factory=DetectionSettings)
    audio_index: int | None = None
