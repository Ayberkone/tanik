"""SourceAFIS 3.18.1 runtime dependencies — the single pinned list.

Why this exists: the vendored ``sourceafis-3.18.1.jar`` is the plain Maven
artifact, not a fat jar. On its own, loading ``FingerprintTemplate`` fails with
``NoClassDefFoundError: com.fasterxml.jackson.core.JsonFactory``. The JVM needs
SourceAFIS *plus* the jars listed here on its classpath.

The list is SourceAFIS 3.18.1's compile-scope dependencies from its Maven
Central POM, plus their own runtime dependencies (jackson-core/annotations,
slf4j-api). Every jar is checked against the SHA-1 pinned here; a mismatch is
an error, never a warning. Jars are downloaded (bounded: per-request timeout and
a size cap) into a gitignored folder; none of them is committed.

    python -m tanik_inference.vendor.sourceafis_deps fetch [DIR]

``DIR`` defaults to :data:`DEFAULT_DEPS_DIR` (``tanik_inference/vendor/deps``).
The evaluation harness (``tests/evaluation/sourceafis_deps.py``) imports this
module instead of keeping its own copy.
"""

from __future__ import annotations

import hashlib
import logging
import os
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import List, Tuple

logger = logging.getLogger(__name__)

MAVEN = "https://repo1.maven.org/maven2"
MAX_JAR_BYTES = 30 * 1024 * 1024  # fastutil is the largest at ~23 MB
TIMEOUT_S = 60

DEFAULT_DEPS_DIR = Path(__file__).resolve().parent / "deps"

# (groupId, artifactId, version, sha1 of the .jar as published on Maven Central)
DEPS: Tuple[Tuple[str, str, str, str], ...] = (
    ("com.machinezoo.stagean", "stagean", "1.3.0", "65102e4e96b7723ee798a6f00bb6748a5dc37507"),
    ("com.machinezoo.closeablescope", "closeablescope", "1.0.1", "24945163b28082714ab2e3c19622b9fbe0410d54"),
    ("com.machinezoo.noexception", "noexception", "1.9.1", "ff1bd6a895b36189a93baaa22e530fdb00314365"),
    ("com.machinezoo.fingerprintio", "fingerprintio", "1.3.1", "19646646d35e4e5eb25f6ed0778517a0430482ab"),
    ("it.unimi.dsi", "fastutil", "8.5.12", "c24946d46824bd528054bface3231d2ecb7e95e8"),
    ("commons-io", "commons-io", "2.15.0", "5c3c2db10f6f797430a7f9c696b4d1273768c924"),
    ("com.google.code.gson", "gson", "2.10.1", "b3add478d4382b78ea20b1671390a858002feb6c"),
    ("com.fasterxml.jackson.core", "jackson-databind", "2.15.3", "a734bc2c47a9453c4efa772461a3aeb273c010d9"),
    ("com.fasterxml.jackson.core", "jackson-core", "2.15.3", "60d600567c1862840397bf9ff5a92398edc5797b"),
    ("com.fasterxml.jackson.core", "jackson-annotations", "2.15.3", "79baf4e605eb3bbb60b1c475d44a7aecceea1d60"),
    ("com.fasterxml.jackson.dataformat", "jackson-dataformat-cbor", "2.15.3", "c30a4e69e760401a98b9fa458a4f2db6fe392d7f"),
    ("com.github.mhshams", "jnbis", "2.1.2", "e0dd38c347cf94ad1fe82eabb0b8e61931088de9"),
    ("org.slf4j", "slf4j-api", "2.0.9", "7cf2726fdcfbc8610f9a71fb3ed639871f315340"),
)

FETCH_HINT = "python -m tanik_inference.vendor.sourceafis_deps fetch"


def jar_name(artifact: str, version: str) -> str:
    return f"{artifact}-{version}.jar"


def jar_url(group: str, artifact: str, version: str) -> str:
    return f"{MAVEN}/{group.replace('.', '/')}/{artifact}/{version}/{jar_name(artifact, version)}"


def sha1(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def missing(jar_dir: Path) -> List[str]:
    """Jar names absent from ``jar_dir`` or failing their pinned SHA-1."""
    bad = []
    for _g, a, v, digest in DEPS:
        p = jar_dir / jar_name(a, v)
        if not p.is_file() or sha1(p) != digest:
            bad.append(jar_name(a, v))
    return bad


def classpath(jar_dir: Path) -> List[str]:
    """Absolute paths of the pinned dependency jars; raises if any is missing/corrupt."""
    bad = missing(jar_dir)
    if bad:
        raise FileNotFoundError(
            f"SourceAFIS dependency jars missing or corrupt in {jar_dir}: {', '.join(bad)}. "
            f"Run: {FETCH_HINT} {jar_dir}"
        )
    return [str((jar_dir / jar_name(a, v)).resolve()) for _g, a, v, _d in DEPS]


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=TIMEOUT_S) as r:  # noqa: S310  fixed https Maven URL
        return r.read(MAX_JAR_BYTES + 1)


def fetch(jar_dir: Path = DEFAULT_DEPS_DIR) -> None:
    """Download every pinned jar not already present and valid; verify each SHA-1.

    A jar is written only after its checksum matches, via a temp file + rename,
    so a failed or tampered download never leaves a file that looks valid.
    """
    jar_dir.mkdir(parents=True, exist_ok=True)
    for g, a, v, digest in DEPS:
        dest = jar_dir / jar_name(a, v)
        if dest.is_file() and sha1(dest) == digest:
            continue
        data = _download(jar_url(g, a, v))
        if len(data) > MAX_JAR_BYTES:
            raise RuntimeError(f"{dest.name}: larger than {MAX_JAR_BYTES} bytes, refusing")
        got = hashlib.sha1(data).hexdigest()
        if got != digest:
            raise RuntimeError(f"{dest.name}: sha1 {got} != pinned {digest}")
        fd, tmp = tempfile.mkstemp(dir=jar_dir, prefix=f".{dest.name}.", suffix=".part")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            # mkstemp creates 0600; the jars are public Maven artifacts and
            # must be readable by the non-root user the service runs as.
            os.chmod(tmp, 0o644)
            os.replace(tmp, dest)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        logger.info("fetched %s", dest.name)


def main(argv: List[str]) -> int:
    if not argv or argv[0] != "fetch" or len(argv) > 2:
        print(f"usage: {FETCH_HINT} [DIR]", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    jar_dir = Path(argv[1]) if len(argv) == 2 else DEFAULT_DEPS_DIR
    fetch(jar_dir)
    print(f"{len(DEPS)} SourceAFIS dependency jars verified in {jar_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
