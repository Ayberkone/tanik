"""sourceafis_deps: pinned list sanity + classpath checks (no network, no JVM)."""

import hashlib

import pytest

import sourceafis_deps as deps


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
    monkeypatch.setattr(deps, "DEPS", (("g.x", "lib", "1.0", digest),))
    with pytest.raises(FileNotFoundError, match="sourceafis_deps.py fetch"):
        deps.classpath(tmp_path)
    (tmp_path / "lib-1.0.jar").write_bytes(body)
    assert deps.classpath(tmp_path) == [str((tmp_path / "lib-1.0.jar").resolve())]
