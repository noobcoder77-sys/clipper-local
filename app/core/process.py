"""Subprocesos sin consola, con drenaje acotado y cancelación incluso si no emiten datos."""
from collections import deque
from functools import lru_cache
from pathlib import Path
import os
import queue
import shutil
import subprocess
import threading


class OperationCancelled(Exception):
    pass


class MediaError(Exception):
    pass


class CancelToken:
    def __init__(self):
        self._event = threading.Event()

    def cancel(self):
        self._event.set()

    def check(self):
        if self._event.is_set():
            raise OperationCancelled("Operación cancelada.")


@lru_cache(maxsize=4)
def executable(name):
    configured = os.environ.get("CLIPPER_" + name.upper())
    import sys
    root = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    local = root / "tools" / (name + ".exe")
    result = configured or (str(local) if local.is_file() else shutil.which(name))
    if not result:
        raise MediaError(f"No se encontró {name}. Añádelo a tools o configura CLIPPER_{name.upper()}.")
    return result


def run_stream(args, token=None, on_data=None):
    token = token or CancelToken()
    token.check()
    errors = deque(maxlen=32)
    output = queue.Queue(maxsize=16)
    done = threading.Event()
    try:
        proc = subprocess.Popen([str(x) for x in args], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    except OSError as exc:
        raise MediaError(f"No se pudo ejecutar {args[0]}: {exc}") from exc

    def read_output():
        try:
            while chunk := proc.stdout.read1(65536):
                while not done.is_set():
                    try:
                        output.put(chunk, timeout=0.05)
                        break
                    except queue.Full:
                        pass
                if done.is_set():
                    break
        finally:
            while not done.is_set():
                try:
                    output.put(None, timeout=0.05)
                    break
                except queue.Full:
                    pass

    def read_errors():
        while chunk := proc.stderr.read1(4096):
            errors.append(chunk)

    readers = [threading.Thread(target=read_output, daemon=True), threading.Thread(target=read_errors, daemon=True)]
    for reader in readers:
        reader.start()
    try:
        while True:
            token.check()
            try:
                chunk = output.get(timeout=0.05)
            except queue.Empty:
                continue
            if chunk is None:
                break
            if on_data:
                on_data(chunk)
        while proc.poll() is None:
            token.check()
            done.wait(0.05)
        token.check()
        readers[1].join(timeout=2)
        if proc.returncode:
            detail = b"".join(errors).decode("utf-8", errors="replace")[-5000:]
            raise MediaError(f"El proceso terminó con error ({proc.returncode}).\n{detail}")
    finally:
        done.set()
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        for reader in readers:
            reader.join(timeout=2)
        proc.stdout.close()
        proc.stderr.close()


def capture(args, token=None):
    chunks = []
    total = 0

    def collect(chunk):
        nonlocal total
        total += len(chunk)
        if total > 8 * 1024 * 1024:
            raise MediaError("La respuesta de metadatos excede el límite permitido.")
        chunks.append(chunk)

    run_stream(args, token, collect)
    return b"".join(chunks)
