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
