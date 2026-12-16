"""JVM classpath for SourceAFIS: built and checked without starting a JVM.

The vendored SourceAFIS jar needs its runtime dependencies on the classpath;
these tests pin that ``jvm_classpath`` includes them, honours
``TANIK_SOURCEAFIS_DEPS_DIR``, and that ``_ensure_jvm`` refuses to start a JVM
(with an error naming the missing jars) when any is absent. JPype is replaced
by a stub module, so this runs on machines with no Java or JPype.
"""

import hashlib
import sys
import types

import pytest

from tanik_inference import fingerprint_engine
from tanik_inference.config import settings
from tanik_inference.vendor import sourceafis_deps, sourceafis_jar_path


@pytest.fixture
def fake_deps(tmp_path, monkeypatch):
    """Two fake pinned jars, written with matching SHA-1s, in ``tmp_path``."""
    blobs = {"alpha": b"alpha jar", "beta": b"beta jar"}
    monkeypatch.setattr(
        sourceafis_deps,
        "DEPS",
        tuple(("g", a, "1.0", hashlib.sha1(b).hexdigest()) for a, b in blobs.items()),
    )
    for a, b in blobs.items():
        (tmp_path / sourceafis_deps.jar_name(a, "1.0")).write_bytes(b)
    return tmp_path


@pytest.fixture
def fake_jpype(monkeypatch):
    calls = []
    mod = types.ModuleType("jpype")
    mod.isJVMStarted = lambda: False
    mod.startJVM = lambda *args, **kw: calls.append((args, kw))
    monkeypatch.setitem(sys.modules, "jpype", mod)
    monkeypatch.setitem(sys.modules, "jpype.imports", types.ModuleType("jpype.imports"))
    monkeypatch.setattr(fingerprint_engine, "_jvm_started", False)
    return calls


def test_classpath_is_sourceafis_jar_plus_every_dep(fake_deps):
    cp = fingerprint_engine.jvm_classpath(fake_deps)
    assert cp[0] == str(sourceafis_jar_path())
    assert cp[1:] == [
        str((fake_deps / "alpha-1.0.jar").resolve()),
        str((fake_deps / "beta-1.0.jar").resolve()),
    ]


def test_classpath_uses_configured_deps_dir(fake_deps, monkeypatch):
    monkeypatch.setattr(settings, "sourceafis_deps_dir", str(fake_deps))
    assert len(fingerprint_engine.jvm_classpath()) == 3


def test_classpath_defaults_to_vendor_deps_dir(monkeypatch):
    monkeypatch.setattr(settings, "sourceafis_deps_dir", None)
    seen = []
    monkeypatch.setattr(sourceafis_deps, "classpath", lambda d: seen.append(d) or [])
    fingerprint_engine.jvm_classpath()
    assert seen == [sourceafis_deps.DEFAULT_DEPS_DIR]


def test_missing_dep_error_names_the_jar_and_fetch_command(fake_deps):
    (fake_deps / "beta-1.0.jar").unlink()
    with pytest.raises(FileNotFoundError) as exc:
        fingerprint_engine.jvm_classpath(fake_deps)
    msg = str(exc.value)
    assert "beta-1.0.jar" in msg and "alpha-1.0.jar" not in msg
    assert sourceafis_deps.FETCH_HINT in msg


def test_corrupt_dep_is_rejected(fake_deps):
    (fake_deps / "alpha-1.0.jar").write_bytes(b"tampered")
    with pytest.raises(FileNotFoundError, match="alpha-1.0.jar"):
        fingerprint_engine.jvm_classpath(fake_deps)


def test_ensure_jvm_starts_with_full_classpath(fake_deps, fake_jpype, monkeypatch):
    monkeypatch.setattr(settings, "sourceafis_deps_dir", str(fake_deps))
    fingerprint_engine._ensure_jvm()
    assert fake_jpype == [
        (("-Xrs",), {"classpath": fingerprint_engine.jvm_classpath(fake_deps)})
    ]
    fingerprint_engine._ensure_jvm()  # started once per process
    assert len(fake_jpype) == 1


def test_ensure_jvm_does_not_start_when_a_dep_is_missing(fake_deps, fake_jpype, monkeypatch):
    (fake_deps / "alpha-1.0.jar").unlink()
    monkeypatch.setattr(settings, "sourceafis_deps_dir", str(fake_deps))
    with pytest.raises(FileNotFoundError, match="alpha-1.0.jar"):
        fingerprint_engine._ensure_jvm()
    assert fake_jpype == []
    assert fingerprint_engine._jvm_started is False
