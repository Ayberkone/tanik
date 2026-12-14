"""SourceAFIS dependency list: pin sanity, classpath checks, fetch verification.

No network and no JVM: downloads are replaced with in-memory bytes.
"""

import hashlib

import pytest

from tanik_inference.vendor import sourceafis_deps as deps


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


def test_default_deps_dir_is_inside_the_vendor_package():
    assert deps.DEFAULT_DEPS_DIR.name == "deps"
    assert deps.DEFAULT_DEPS_DIR.parent.name == "vendor"


def test_missing_reports_absent_and_corrupt_jars(tmp_path):
    assert len(deps.missing(tmp_path)) == len(deps.DEPS)
    _g, a, v, _d = deps.DEPS[0]
    (tmp_path / deps.jar_name(a, v)).write_bytes(b"not the real jar")
    assert deps.jar_name(a, v) in deps.missing(tmp_path)


def test_classpath_accepts_matching_sha1(tmp_path, monkeypatch):
    body = b"fake jar"
    monkeypatch.setattr(deps, "DEPS", (("g.x", "lib", "1.0", hashlib.sha1(body).hexdigest()),))
    with pytest.raises(FileNotFoundError, match="sourceafis_deps fetch"):
        deps.classpath(tmp_path)
    (tmp_path / "lib-1.0.jar").write_bytes(body)
    assert deps.classpath(tmp_path) == [str((tmp_path / "lib-1.0.jar").resolve())]


def test_fetch_writes_jar_whose_sha1_matches(tmp_path, monkeypatch):
    body = b"genuine jar bytes"
    monkeypatch.setattr(deps, "DEPS", (("g.x", "lib", "1.0", hashlib.sha1(body).hexdigest()),))
    urls = []
    monkeypatch.setattr(deps, "_download", lambda url: urls.append(url) or body)
    deps.fetch(tmp_path)
    assert (tmp_path / "lib-1.0.jar").read_bytes() == body
    assert urls == ["https://repo1.maven.org/maven2/g/x/lib/1.0/lib-1.0.jar"]
    # second run: already valid, no download
    deps.fetch(tmp_path)
    assert len(urls) == 1


def test_fetched_jar_is_world_readable(tmp_path, monkeypatch):
    # The Docker image fetches as root and runs as a non-root user: a 0600
    # jar (mkstemp's default) made every fingerprint request fail with EACCES.
    body = b"genuine jar bytes"
    monkeypatch.setattr(deps, "DEPS", (("g.x", "lib", "1.0", hashlib.sha1(body).hexdigest()),))
    monkeypatch.setattr(deps, "_download", lambda url: body)
    deps.fetch(tmp_path)
    assert (tmp_path / "lib-1.0.jar").stat().st_mode & 0o777 == 0o644


def test_fetch_rejects_tampered_jar_and_leaves_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(deps, "DEPS", (("g.x", "lib", "1.0", hashlib.sha1(b"genuine").hexdigest()),))
    monkeypatch.setattr(deps, "_download", lambda url: b"tampered")
    with pytest.raises(RuntimeError, match="sha1 .* != pinned"):
        deps.fetch(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_fetch_rejects_oversized_download(tmp_path, monkeypatch):
    monkeypatch.setattr(deps, "DEPS", (("g.x", "lib", "1.0", "0" * 40),))
    monkeypatch.setattr(deps, "MAX_JAR_BYTES", 4)
    monkeypatch.setattr(deps, "_download", lambda url: b"12345")
    with pytest.raises(RuntimeError, match="larger than"):
        deps.fetch(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_main_usage_error_without_fetch_subcommand(capsys):
    assert deps.main([]) == 2
    assert "usage" in capsys.readouterr().err
