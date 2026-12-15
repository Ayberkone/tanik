"""The inference server must shut down gracefully after a fingerprint request.

Two JVM-in-Python failure modes this guards against, both of which only show in
a real process (TestClient never reaches signal handling or interpreter exit):

1. Signal theft (the bug seen on 2026-12-15): HotSpot installs its own
   SIGTERM/SIGINT handlers when JPype starts it. After the first fingerprint
   request, ``docker compose down`` (SIGTERM) or Ctrl-C killed the process at
   once (exit 143/130) without uvicorn's "Shutting down" sequence, dropping
   in-flight requests. Fixed by starting the JVM with ``-Xrs``.
2. Exit hang (suspected, not reproduced for the server): JPype's
   ``DestroyJavaVM`` hangs at exit when the JVM was started on a now-dead
   worker thread (the CLI hit this; see ``fingerprint_engine.start_jvm``). The
   deadline below fails the test if the server ever stops exiting.
"""

import io
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path

import pytest

jpype = pytest.importorskip("jpype")

from tanik_inference import fingerprint_engine  # noqa: E402

try:
    fingerprint_engine.jvm_classpath()
except FileNotFoundError as exc:  # pragma: no cover - depends on fetched jars
    pytest.skip(f"SourceAFIS jars not fetched: {exc}", allow_module_level=True)

APP_DIR = Path(__file__).resolve().parents[1]
EXIT_DEADLINE_S = 15


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _multipart(image: bytes) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    body = io.BytesIO()
    body.write(f"--{boundary}\r\n".encode())
    body.write(b'Content-Disposition: form-data; name="image"; filename="fp.png"\r\n')
    body.write(b"Content-Type: image/png\r\n\r\n")
    body.write(image)
    body.write(f"\r\n--{boundary}--\r\n".encode())
    return body.getvalue(), f"multipart/form-data; boundary={boundary}"


def _wait_healthy(base: str, proc: subprocess.Popen, timeout_s: float = 60) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise AssertionError(f"server exited early with {proc.returncode}")
        try:
            with urllib.request.urlopen(f"{base}/api/v1/health", timeout=2):
                return
        except OSError:
            time.sleep(0.3)
    raise AssertionError("server did not become healthy")


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGINT], ids=["SIGTERM", "SIGINT"])
def test_server_shuts_down_gracefully_after_fingerprint_request(sig, fingerprint_bytes, tmp_path):
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = {**os.environ, "TANIK_DB_URL": "sqlite:///:memory:", "PYTHONPATH": str(APP_DIR)}
    log_path = tmp_path / "server.log"
    with open(log_path, "wb") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "tanik_inference.main:app",
             "--host", "127.0.0.1", "--port", str(port)],
            cwd=APP_DIR, env=env, stdout=log, stderr=subprocess.STDOUT,
        )
    try:
        _wait_healthy(base, proc)
        body, ctype = _multipart(fingerprint_bytes["subject_a001_right_index"])
        req = urllib.request.Request(
            f"{base}/api/v1/fingerprint/enroll", data=body,
            headers={"Content-Type": ctype}, method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            assert resp.status == 201

        proc.send_signal(sig)
        try:
            proc.wait(timeout=EXIT_DEADLINE_S)
        except subprocess.TimeoutExpired:
            pytest.fail(
                f"server still running {EXIT_DEADLINE_S}s after {sig.name} "
                f"(JVM exit hang). Log:\n{log_path.read_text(errors='replace')[-2000:]}"
            )
        log_text = log_path.read_text(errors="replace")
        assert "Application shutdown complete" in log_text, (
            f"{sig.name} killed the server without uvicorn's graceful shutdown "
            f"(exit {proc.returncode}; JVM signal handlers, missing -Xrs?). "
            f"Log:\n{log_text[-2000:]}"
        )
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)
