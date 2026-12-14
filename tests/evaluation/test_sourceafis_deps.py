"""sourceafis_deps (eval harness): re-exports the service's single pinned list.

The list itself is tested in apps/inference/tests/test_sourceafis_deps.py; the
four checks below keep their original ids here (from before the move) and run
against the harness's re-exports, so the harness interface stays covered.
"""

import hashlib

import pytest

import sourceafis_deps as deps
from tanik_inference.vendor import sourceafis_deps as service_deps


def test_harness_uses_the_service_list_not_a_copy():
    assert deps.DEPS is service_deps.DEPS
    assert deps.classpath is service_deps.classpath
    assert deps.fetch is service_deps.fetch


def test_missing_reports_every_jar_in_an_empty_dir(tmp_path):
    assert len(deps.missing(tmp_path)) == len(deps.DEPS)


def test_start_jvm_uses_the_service_classpath(tmp_path, monkeypatch):
    """--jar-dir starts the JVM with fingerprint_engine.jvm_classpath, not a hand-built list."""
    import sys
    import types

    from tanik_inference import fingerprint_engine

    calls = []
    fake = types.ModuleType("jpype")
    fake.isJVMStarted = lambda: False
    fake.startJVM = lambda **kw: calls.append(kw)
    monkeypatch.setitem(sys.modules, "jpype", fake)
    monkeypatch.setattr(fingerprint_engine, "jvm_classpath", lambda d: ["sourceafis.jar", str(d)])

    deps.start_jvm(tmp_path)

    assert calls == [{"classpath": ["sourceafis.jar", str(tmp_path)]}]


def test_pins_are_well_formed_and_unique():
    names = [deps.jar_name(a, v) for _g, a, v, _d in deps.DEPS]
    assert len(names) == len(set(names))
    for _g, _a, _v, digest in deps.DEPS:
        assert len(digest) == 40 and int(digest, 16) >= 0
    # the class whose absence broke the vendored jar must be covered
    assert any(a == "jackson-core" for _g, a, _v, _d in deps.DEPS)


def test_jar_url_is_maven_central_layout():
    assert deps.jar_url("com.fasterxml.jackson.core", "jackson-core", "2.15.3") == (
        "https://repo1.maven.org/maven2/com/fasterxml/jackson/core/jackson-core/2.15.3/jackson-core-2.15.3.jar"
    )


def test_missing_reports_absent_and_corrupt_jars(tmp_path):
    assert len(deps.missing(tmp_path)) == len(deps.DEPS)
    _g, a, v, _d = deps.DEPS[0]
    (tmp_path / deps.jar_name(a, v)).write_bytes(b"not the real jar")
    assert deps.jar_name(a, v) in deps.missing(tmp_path)


def test_classpath_accepts_matching_sha1(tmp_path, monkeypatch):
    body = b"fake jar"
    digest = hashlib.sha1(body).hexdigest()
    # classpath() reads the list from the service module the harness re-exports
    monkeypatch.setattr(service_deps, "DEPS", (("g.x", "lib", "1.0", digest),))
    with pytest.raises(FileNotFoundError, match="sourceafis_deps fetch"):
        deps.classpath(tmp_path)
    (tmp_path / "lib-1.0.jar").write_bytes(body)
    assert deps.classpath(tmp_path) == [str((tmp_path / "lib-1.0.jar").resolve())]
