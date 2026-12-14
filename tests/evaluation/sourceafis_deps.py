"""Evaluation-harness view of SourceAFIS's runtime dependencies.

The pinned list, checksum checks and ``fetch`` live in the service at
``tanik_inference.vendor.sourceafis_deps`` (single source of truth); this module
re-exports them and adds :func:`start_jvm`, which starts JPype's JVM with the
service's own classpath (``fingerprint_engine.jvm_classpath``) for a ``--jar-dir``
other than the configured one. ``_ensure_jvm`` sees the running JVM and reuses it.

    python -m tanik_inference.vendor.sourceafis_deps fetch DIR   # download + verify
"""

from __future__ import annotations

from pathlib import Path

from tanik_inference.vendor.sourceafis_deps import (  # noqa: F401  re-exported
    DEPS,
    MAVEN,
    MAX_JAR_BYTES,
    TIMEOUT_S,
    classpath,
    fetch,
    jar_name,
    jar_url,
    missing,
    sha1,
)


def start_jvm(jar_dir: Path) -> None:
    """Start JPype's JVM with SourceAFIS + its dependencies (no-op if already running)."""
    import jpype

    from tanik_inference.fingerprint_engine import jvm_classpath

    if not jpype.isJVMStarted():
        jpype.startJVM(classpath=jvm_classpath(jar_dir))
