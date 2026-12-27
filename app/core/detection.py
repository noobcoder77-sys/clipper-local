"""Candidatos por contraste sonoro; la puntuación no representa calidad creativa."""
import numpy as np

from .models import Candidate


def detect_candidates(envelope, duration, settings, token=None, progress=None):
    settings.validate()
    db = envelope.db
    if not len(db):
        return []
    radius = max(1, round(30 / envelope.window))
    threshold = 14 - settings.sensitivity * 0.1
    floor = -45 - settings.sensitivity * 0.08
    global_base = float(np.percentile(db, 35))
    events = []
    active = None
    for i, value in enumerate(db):
        if i % 256 == 0:
            if token:
                token.check()
            if progress:
                progress(int(i / len(db) * 100), "Buscando cambios de intensidad…")
        baseline = float(np.percentile(db[max(0, i-radius):i+radius+1], 35))
        baseline = max(baseline, global_base - 12)
        contrast = float(value) - baseline
        if value > floor and contrast >= threshold:
            score = min(100.0, max(0.0, contrast / 30 * 100))
            if active is None or score > active[1]:
                active = (min(duration, (i + 0.5) * envelope.window), score)
        elif active is not None:
            events.append(active)
            active = None
    if active:
        events.append(active)
    # Conserva primero los eventos más intensos y suprime intervalos solapados.
    chosen = []
    for event, score in sorted(events, key=lambda e: e[1], reverse=True):
        start, end = max(0.0, event-settings.before), min(duration, event+settings.after)
        if end <= start or any(start < c.end and end > c.start for c in chosen):
            continue
        chosen.append(Candidate(0, start, end, event, round(score, 1)))
        if len(chosen) >= settings.max_candidates:
            break
    chosen.sort(key=lambda c: c.start)
    for i, item in enumerate(chosen, 1):
        item.id = i
    if token:
        token.check()
    return chosen
