from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

import numpy as np
import pytest

from app.core.audio import AudioEnvelope, analyze_audio
from app.core.detection import detect_candidates
from app.core.export import export_clip
from app.core.media import probe
from app.core.models import Candidate, DetectionSettings, Project
from app.core.process import CancelToken, MediaError, OperationCancelled, capture, run_stream
from app.core.projects import load_project, save_project


def test_probe_short_special_path(clips):
    media = probe(clips["short"])
    assert 5.9 <= media.duration <= 6.2
    assert (media.width, media.height, media.fps) == (160, 90, 12)
    assert media.codec == "h264"
    assert media.audio_tracks[0].codec == "aac"


def test_no_audio(clips):
    media = probe(clips["silent"])
    assert not media.audio_tracks
    with pytest.raises(MediaError, match="no tiene pistas"):
        analyze_audio(media, DetectionSettings())


def test_real_audio_and_detection(clips):
    media = probe(clips["bursts"])
    settings = DetectionSettings()
    updates = []
    envelope = analyze_audio(media, settings, progress=lambda n, msg: updates.append(n))
    candidates = detect_candidates(envelope, media.duration, settings)
    assert envelope.db.nbytes < 2000
    assert updates[-1] == 100 and updates == sorted(updates)
    assert len(candidates) == 3
    assert candidates[0].start == 0
    assert candidates[-1].end == pytest.approx(media.duration)
    assert 38 < candidates[1].event < 41
    assert all(candidates[i].end <= candidates[i+1].start for i in range(len(candidates)-1))


def test_constant_audio_no_false_spikes(clips):
    media = probe(clips["short"])
    env = analyze_audio(media, DetectionSettings())
    assert detect_candidates(env, media.duration, DetectionSettings()) == []


def envelope_with_peaks(duration, peaks):
    db = np.full(duration*4, -40, dtype=np.float32)
    for seconds in peaks:
        db[int(seconds*4)] = -8
    return AudioEnvelope(db, .25, duration)


@pytest.mark.parametrize("seconds", [0, 1, 39.75])
def test_events_boundaries(seconds):
    found = detect_candidates(envelope_with_peaks(40, [seconds]), 40, DetectionSettings())
    assert len(found) == 1
    assert 0 <= found[0].start < found[0].end <= 40
    assert found[0].start <= seconds <= found[0].end


def test_close_peaks_and_limit():
    env = envelope_with_peaks(100, [20, 21, 60, 95])
    assert len(detect_candidates(env, 100, DetectionSettings())) == 3
    assert len(detect_candidates(env, 100, DetectionSettings(max_candidates=2))) == 2


def test_sensitivity():
    db = np.full(400, -30, dtype=np.float32)
    db[100] = -22
    env = AudioEnvelope(db, .25, 100)
    assert not detect_candidates(env, 100, DetectionSettings(sensitivity=1))
    assert detect_candidates(env, 100, DetectionSettings(sensitivity=100))


def test_silent_empty_and_tiny():
    settings = DetectionSettings()
    assert not detect_candidates(AudioEnvelope(np.array([]), .25, 0), .1, settings)
    assert not detect_candidates(AudioEnvelope(np.full(4, -120), .25, 1), 1, settings)
    assert not detect_candidates(AudioEnvelope(np.full(4, -5), .25, 1), 1, settings)


@pytest.mark.parametrize("mode,extension", [("preciso", ".mp4"), ("rapido", ".mkv")])
def test_export_modes(clips, tmp_path, mode, extension):
    media = probe(clips["short"])
    source_before = Path(media.path).read_bytes()
    destination = tmp_path / ("clip ñ # [espacios]"+extension)
    updates = []
    export_clip(media, Candidate(1, 1, 3, 2, 50), destination, mode, progress=lambda n, msg: updates.append(n))
    result = probe(destination)
    assert 1.8 <= result.duration <= (2.3 if mode == "preciso" else 4.5)
    assert result.width == media.width and result.audio_tracks
    assert Path(media.path).read_bytes() == source_before
    assert updates[-1] == 100
    assert not list(tmp_path.glob(".clipper-*"))


def test_export_no_audio(clips, tmp_path):
    media = probe(clips["silent"])
    target = tmp_path / "silencioso.mp4"
    export_clip(media, Candidate(1, .25, 1.75, 1, 0), target)
    assert not probe(target).audio_tracks


def test_no_overwrite_or_original(clips, tmp_path):
    media = probe(clips["short"])
    c = Candidate(1, 0, 1, .5, 20)
    target = tmp_path / "existente.mp4"
    target.write_bytes(b"no tocar")
    for path in (target, Path(media.path)):
        with pytest.raises(FileExistsError):
            export_clip(media, c, path)
    assert target.read_bytes() == b"no tocar"


def test_export_publish_race(clips, tmp_path):
    media = probe(clips["short"])
    target = tmp_path / "carrera.mp4"

    def on_progress(n, msg):
        if not target.exists():
            target.write_bytes(b"otro proceso")

    with pytest.raises(FileExistsError):
        export_clip(media, Candidate(1, 0, 2, 1, 10), target, progress=on_progress)
    assert target.read_bytes() == b"otro proceso"
    assert not list(tmp_path.glob(".clipper-*"))


def test_cancel_process_without_output():
    token = CancelToken()
    timer = threading.Timer(.2, token.cancel)
    timer.start()
    started = time.monotonic()
    try:
        with pytest.raises(OperationCancelled):
            run_stream([sys.executable, "-c", "import time; time.sleep(20)"], token)
    finally:
        timer.cancel()
    assert time.monotonic()-started < 3


def test_process_drains_large_stderr():
    result = capture([sys.executable, "-c", "import sys; sys.stderr.write('x'*2000000); sys.stdout.write('ok')"])
    assert result == b"ok"


def test_process_failure():
    with pytest.raises(MediaError, match="fallo comprobado"):
        run_stream([sys.executable, "-c", "import sys; sys.stderr.write('fallo comprobado'); sys.exit(2)"])


def test_missing_executable():
    with pytest.raises(MediaError, match="No se pudo ejecutar"):
        run_stream(["not-a-real-clipper-tool-123.exe"])


def test_decode_and_probe_errors(clips, tmp_path):
    bad = tmp_path / "roto.mp4"
    bad.write_bytes(b"not a video")
    with pytest.raises(MediaError):
        probe(bad)
    media = replace(probe(clips["short"]), path=str(bad))
    with pytest.raises(MediaError):
        analyze_audio(media, DetectionSettings())


def test_failed_export_cleans_own_partial(clips, tmp_path):
    media = replace(probe(clips["short"]), path=str(tmp_path / "inexistente.mp4"))
    with pytest.raises(MediaError):
        export_clip(media, Candidate(1, 0, 1, .5, 10), tmp_path / "salida.mp4")
    assert not list(tmp_path.iterdir())


def test_cancel_audio_and_export(clips, tmp_path):
    media = probe(clips["bursts"])
    token = CancelToken()
    with pytest.raises(OperationCancelled):
        analyze_audio(media, DetectionSettings(), token, lambda *_: token.cancel())
    token = CancelToken()
    with pytest.raises(OperationCancelled):
        export_clip(media, Candidate(1, 0, 60, 30, 10), tmp_path / "cancelado.mp4", token=token, progress=lambda *_: token.cancel())
    assert not list(tmp_path.iterdir())


def test_cancel_before_start(clips, tmp_path):
    token = CancelToken()
    token.cancel()
    media = probe(clips["short"])
    with pytest.raises(OperationCancelled):
        analyze_audio(media, DetectionSettings(), token)
    with pytest.raises(OperationCancelled):
        export_clip(media, Candidate(1, 0, 1, .5, 5), tmp_path / "x.mp4", token=token)
    with pytest.raises(OperationCancelled):
        detect_candidates(envelope_with_peaks(40, [1]), 40, DetectionSettings(), token)


def test_project_roundtrip_and_overwrite(clips, tmp_path):
    media = probe(clips["short"])
    project = Project(media, [Candidate(1, .25, 3.5, 1, 55, "aceptado")], DetectionSettings(70), media.audio_tracks[0].index)
    target = tmp_path / "proyecto ñ.json"
    save_project(project, target)
    restored, changed = load_project(target)
    assert restored == project and not changed
    assert not Path(json.loads(target.read_text(encoding="utf-8"))["media"]["path"]).is_absolute()
    with pytest.raises(FileExistsError):
        save_project(project, target)
    project.candidates[0].status = "descartado"
    save_project(project, target, overwrite=True)
    assert load_project(target)[0].candidates[0].status == "descartado"


def test_project_changed_source(clips, tmp_path):
    media = probe(clips["short"])
    target = tmp_path / "project.json"
    save_project(Project(media), target)
    data = json.loads(target.read_text(encoding="utf-8"))
    data["source_signature"]["size"] += 1
    target.write_text(json.dumps(data), encoding="utf-8")
    assert load_project(target)[1]


@pytest.mark.parametrize("bad", [{}, {"version": 99}, {"version": 1, "media": {}}])
def test_invalid_projects(tmp_path, bad):
    target = tmp_path / "bad.json"
    target.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError):
        load_project(target)


@pytest.mark.parametrize("start,end", [(-1, 1), (2, 1), (0, 50), (float("nan"), 2)])
def test_invalid_segments(start, end):
    with pytest.raises(ValueError):
        Candidate(1, start, end, 1, 50).validate(10)


def test_invalid_settings():
    with pytest.raises(ValueError):
        DetectionSettings(before=float("nan")).validate()
    with pytest.raises(ValueError):
        DetectionSettings(sensitivity=0).validate()


def test_original_cannot_be_project_target(clips):
    media = probe(clips["short"])
    with pytest.raises(ValueError, match="original"):
        save_project(Project(media), media.path, overwrite=True)


def test_delayed_audio_timestamps(tmp_path):
    from app.core.process import executable
    target = tmp_path / "audio retrasado.mkv"
    subprocess.run([executable("ffmpeg"), "-v", "error", "-nostdin", "-n", "-f", "lavfi",
                    "-i", "color=size=96x64:rate=10", "-itsoffset", "2", "-f", "lavfi",
                    "-i", "sine=frequency=440:sample_rate=16000:duration=4", "-t", "6", "-c:v", "libx264",
                    "-preset", "ultrafast", "-c:a", "pcm_s16le", str(target)], check=True, capture_output=True)
    env = analyze_audio(probe(target), DetectionSettings())
    assert np.max(env.db[:7]) < -100
    assert env.db[10] > -30
    assert env.duration == pytest.approx(6, abs=.1)


def test_stereo_phase_and_track_selection(tmp_path):
    from app.core.process import executable
    target = tmp_path / "pistas separadas.mkv"
    # Primera pista silenciosa. Segunda pista estéreo en fase opuesta.
    subprocess.run([executable("ffmpeg"), "-v", "error", "-nostdin", "-n", "-f", "lavfi",
                    "-i", "color=size=96x64:rate=10", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono",
                    "-f", "lavfi", "-i", "aevalsrc=0.5*sin(2*PI*440*t)|-0.5*sin(2*PI*440*t):s=16000",
                    "-map", "0:v", "-map", "1:a", "-map", "2:a", "-t", "3", "-c:v", "libx264",
                    "-preset", "ultrafast", "-c:a", "pcm_s16le", str(target)], check=True, capture_output=True)
    media = probe(target)
    assert len(media.audio_tracks) == 2
    assert np.max(analyze_audio(media, DetectionSettings(), audio_index=1).db) < -100
    assert np.min(analyze_audio(media, DetectionSettings(), audio_index=2).db) > -12
    with pytest.raises(MediaError):
        analyze_audio(media, DetectionSettings(), audio_index=99)
    output = tmp_path / "solo segunda pista.mp4"
    export_clip(media, Candidate(1, 0, 2, 1, 0), output, audio_index=2)
    result = probe(output)
    assert len(result.audio_tracks) == 1 and result.audio_tracks[0].channels == 2
