"""sourceafis_deps (eval harness): re-exports the service's single pinned list.

The list itself is tested in apps/inference/tests/test_sourceafis_deps.py.
"""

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
