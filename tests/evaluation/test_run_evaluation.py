"""run_evaluation: outputs + cache reuse, with a fake engine (no open-iris)."""

import asyncio
import csv
import json
from pathlib import Path

import pytest

from adapters import mmu_rule
from harness import collect_samples
from run_evaluation import evaluate, parse_args


class CountingEngine:
    """Template = subject name; HD 0.1 same subject else 0.5."""

    name = "fake"

    def __init__(self):
        self.encodes = 0
        self.matches = 0

    def template_version(self):
        return "fake/1"

    async def encode(self, image_bytes, **kw):
        self.encodes += 1
        return kw["image_id"].split("_")[1].encode(), None

    async def match(self, a, b):
        self.matches += 1
        return 0.1 if a == b else 0.5


def _mmu(tmp_path: Path) -> Path:
    root = tmp_path / "mmu"
    root.mkdir()
    for subj in ("aeva", "bryan"):
        for i in range(1, 4):
            (root / f"subj_{subj}_{subj}l{i}.bmp").write_bytes(b"x")
    return root


def _run(engine, root, out):
    samples = collect_samples(root, mmu_rule, (".bmp",))
    return asyncio.run(
        evaluate(engine, samples, root=root, out_dir=out, dataset="mmu", modality="iris",
                 threshold=0.37, higher_is_better=False)
    )


def test_outputs_and_counts(tmp_path):
    root, out = _mmu(tmp_path), tmp_path / "out"
    out.mkdir()
    s = _run(CountingEngine(), root, out)
    assert s["counts"]["images"] == 6 and s["counts"]["subjects"] == 2
    m = s["metrics"]
    assert m["genuine_pairs"] == 6 and m["impostor_pairs"] == 9
    assert m["eer"]["eer"] == 0.0
    assert m["at_threshold"]["far"]["errors"] == 0
    assert json.loads((out / "summary.json").read_text())["dataset"] == "mmu"
    rows = list(csv.DictReader((out / "scores.csv").open()))
    assert len(rows) == 15
    # paths are relative to the dataset root, not absolute local paths
    assert all(not r["a"].startswith("/") for r in rows)


def test_rerun_uses_cache_and_reencodes_changed_file(tmp_path):
    root, out = _mmu(tmp_path), tmp_path / "out"
    out.mkdir()
    _run(CountingEngine(), root, out)
    e2 = CountingEngine()
    s2 = _run(e2, root, out)
    assert e2.encodes == 0 and e2.matches == 0
    assert s2["runtime_seconds"]["templates_from_cache"] == 6
    # change one file -> only it is re-encoded, only its 5 pairs rescored
    (root / "subj_aeva_aeval1.bmp").write_bytes(b"changed")
    e3 = CountingEngine()
    _run(e3, root, out)
    assert e3.encodes == 1 and e3.matches == 5


def test_cache_ignored_for_other_engine_version(tmp_path):
    root, out = _mmu(tmp_path), tmp_path / "out"
    out.mkdir()
    _run(CountingEngine(), root, out)
    e2 = CountingEngine()
    e2.template_version = lambda: "fake/2"
    _run(e2, root, out)
    assert e2.encodes == 6


def test_cli_requires_known_dataset():
    with pytest.raises(SystemExit):
        parse_args(["--modality", "iris", "--dataset", "nope", "--path", "."])


def test_fvc_release_inferred_from_path_or_none():
    from run_evaluation import infer_source_label

    assert infer_source_label("fvc", Path("/x/fvc2002/DB1_B")) == "FVC2002 DB1_B"
    assert infer_source_label("fvc", Path("/x/FVC2004_free/DB3_B")) == "FVC2004 DB3_B"
    assert infer_source_label("fvc", Path("/data/DB1_B")) is None  # year unknown
    assert infer_source_label("mmu", Path("/x/fvc2002/mmu")) is None


def test_fvc_run_without_release_is_refused(tmp_path, capsys):
    from run_evaluation import main

    root = tmp_path / "DB1_B"
    root.mkdir()
    (root / "101_1.tif").write_bytes(b"x")
    rc = main(["--modality", "fingerprint", "--dataset", "fvc", "--path", str(root),
               "--out", str(tmp_path / "out")])
    assert rc == 2
    assert "--source-label" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()  # refused before anything is written


def test_source_label_recorded_in_summary(tmp_path):
    samples = collect_samples(_mmu(tmp_path), mmu_rule, (".bmp",))
    s = asyncio.run(
        evaluate(CountingEngine(), samples, root=tmp_path / "mmu", out_dir=tmp_path, dataset="mmu",
                 modality="iris", threshold=0.37, higher_is_better=False, source_label="MMU1 mirror")
    )
    assert json.loads((tmp_path / "summary.json").read_text())["source_label"] == "MMU1 mirror" == s["source_label"]


def test_fvc_adapter_records_no_person_count(tmp_path):
    from adapters import ADAPTERS

    assert ADAPTERS["fvc"].labels_persons is False and ADAPTERS["mmu"].labels_persons is True
    samples = collect_samples(_mmu(tmp_path), mmu_rule, (".bmp",))
    s = asyncio.run(
        evaluate(CountingEngine(), samples, root=tmp_path / "mmu", out_dir=tmp_path, dataset="mmu",
                 modality="iris", threshold=0.37, higher_is_better=False, labels_persons=False)
    )
    assert s["counts"]["subjects"] is None and s["counts"]["identities"] == 2
