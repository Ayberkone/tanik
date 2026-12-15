"""Async-safe wrapper around SourceAFIS (Java) via JPype.

Mirrors the shape of `iris_engine`:
- one process-wide JVM instance, started lazily
- CPU-bound calls offloaded via `run_in_threadpool`
- templates round-trip as bytes so the storage layer stays modality-agnostic

The JVM is started exactly once per process; subsequent calls reuse it. This is
a hard JPype constraint (only one JVM per process for the JVM's lifetime), and
it lines up with FastAPI's single-worker-per-pod deployment model.

JPype is imported lazily so that `import tanik_inference.fingerprint_engine`
does not fail in environments where JPype is not installed (e.g. an
out-of-date local venv). Calls only fail at the point you actually try to
encode or match — the FastAPI app and the iris stack continue to work.
"""

from pathlib import Path
from typing import List, Optional, Tuple

from fastapi.concurrency import run_in_threadpool

from .config import settings
from .vendor import sourceafis_deps, sourceafis_jar_path

name = "fingerprint"

_SOURCEAFIS_VERSION = "3.18.1"

_jvm_started = False


def jvm_classpath(deps_dir: Optional[Path] = None) -> List[str]:
    """SourceAFIS jar + every pinned runtime-dependency jar, as absolute paths.

    The vendored SourceAFIS jar is not a fat jar: without jackson, fastutil &
    co. on the classpath, the first ``FingerprintTemplate`` fails deep inside
    the JVM with ``NoClassDefFoundError``. Checking up front turns that into a
    ``FileNotFoundError`` that names the missing jars and the fetch command.

    ``deps_dir`` defaults to ``TANIK_SOURCEAFIS_DEPS_DIR``, else
    ``tanik_inference/vendor/deps``.
    """
    if deps_dir is None:
        configured = settings.sourceafis_deps_dir
        deps_dir = Path(configured) if configured else sourceafis_deps.DEFAULT_DEPS_DIR
    jar = sourceafis_jar_path()
    if not jar.is_file():
        raise FileNotFoundError(f"vendored SourceAFIS jar missing: {jar}")
    return [str(jar), *sourceafis_deps.classpath(deps_dir)]


def _ensure_jvm() -> None:
    global _jvm_started
    if _jvm_started:
        return
    import jpype
    import jpype.imports  # noqa: F401  enables `from com.machinezoo... import ...`

    if not jpype.isJVMStarted():
        classpath = jvm_classpath()
        # Use JPype's default conversion settings (don't pin convertStrings —
        # the flag's default has flipped between releases and pinning has
        # caused subtle Java-string handling drift in the past).
        # -Xrs: HotSpot otherwise installs its own SIGTERM/SIGINT/SIGHUP
        # handlers, and the first signal after the JVM starts kills the process
        # outright (exit 143/130), skipping uvicorn's graceful shutdown, so
        # in-flight requests are dropped on `docker compose down`. With -Xrs the
        # signals stay with Python. Covered by tests/test_server_shutdown.py.
        jpype.startJVM("-Xrs", classpath=classpath)
    _jvm_started = True


def start_jvm() -> None:
    """Start the JVM now, on the calling thread (no-op if already running).

    A short-lived process should call this on its main thread before any
    fingerprint work. Otherwise the first ``encode``/``match`` starts the
    JVM on an ``asyncio.to_thread`` worker, and JPype's exit hook
    (``DestroyJavaVM`` from the main thread) then hangs forever: the CLI
    printed its result and never exited (seen on macOS, JPype 1.8.1,
    OpenJDK 17).
    """
    _ensure_jvm()


def template_version() -> str:
    return f"sourceafis/{_SOURCEAFIS_VERSION}"


def _encode_sync(image_bytes: bytes) -> Tuple[Optional[bytes], Optional[str]]:
    _ensure_jvm()
    import jpype
    from com.machinezoo.sourceafis import FingerprintImage, FingerprintTemplate

    try:
        # `bytes(...)` is a documented JArray(JByte) constructor input in
        # JPype 1.5+; bytes(serialized) on the way back uses JArray's
        # buffer protocol support.
        image = FingerprintImage(jpype.JArray(jpype.JByte)(bytes(image_bytes)))
        template = FingerprintTemplate(image)
        return bytes(template.toByteArray()), None
    except jpype.JException as exc:
        return None, f"{type(exc).__name__}: {exc.message()}"
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


async def encode(image_bytes: bytes, **_: object) -> Tuple[Optional[bytes], Optional[str]]:
    return await run_in_threadpool(_encode_sync, image_bytes)


def _match_sync(probe: bytes, gallery: bytes) -> float:
    _ensure_jvm()
    import jpype
    from com.machinezoo.sourceafis import FingerprintMatcher, FingerprintTemplate

    probe_template = FingerprintTemplate(jpype.JArray(jpype.JByte)(bytes(probe)))
    gallery_template = FingerprintTemplate(jpype.JArray(jpype.JByte)(bytes(gallery)))
    matcher = FingerprintMatcher(probe_template)
    return float(matcher.match(gallery_template))


async def match(probe: bytes, gallery: bytes) -> float:
    return await run_in_threadpool(_match_sync, probe, gallery)
