"""Several FVC sets scored as one evaluation (FVC2002 DB1_B–DB3_B), with the
synthetic DB4_B kept out of the real-sensor pool."""

import json
from pathlib import Path

import pytest

from metrics import summarize
from perf_doc import render
from run_evaluation import infer_source_label, main


class FingerEngine:
    """Template = finger id incl. set; similarity 80 same finger else 5."""

    name = "fake"

    def template_version(self):
        return "fake/1"

    async def encode(self, image_bytes, **kw):
        return image_bytes, None

    async def match(self, a, b):
        return 80.0 if a == b else 5.0


def _fvc(tmp_path: Path, *sets: str, fingers=(101, 102), impressions=2) -> Path:
    base = tmp_path / "fvc2002"
    for db in sets:
        d = base / db
        d.mkdir(parents=True)
        for f in fingers:
            for i in range(1, impressions + 1):
                (d / f"{f}_{i}.tif").write_bytes(f"{db}:{f}".encode())
    return base


@pytest.fixture(autouse=True)
def fake_engine(monkeypatch):
    import run_evaluation

    monkeypatch.setattr(run_evaluation, "load_engine", lambda modality: FingerEngine())
    monkeypatch.setattr(run_evaluation, "default_threshold", lambda modality: (40.0, True))


def _main(tmp_path, base, sets, *extra):
    return main(["--modality", "fingerprint", "--dataset", "fvc",
                 "--path", *[str(base / s) for s in sets], "--out", str(tmp_path / "out"), *extra])


def test_label_names_a_contiguous_range_of_sets():
    roots = [Path("/x/fvc2002/DB3_B"), Path("/x/fvc2002/DB1_B"), Path("/x/fvc2002/DB2_B")]
    assert infer_source_label("fvc", roots) == "FVC2002 DB1_B–DB3_B"
    assert infer_source_label("fvc", [Path("/x/fvc2002/DB1_B"), Path("/x/fvc2002/DB3_B")]) == "FVC2002 DB1_B, DB3_B"
    assert infer_source_label("fvc", [Path("/x/fvc2002/DB1_B")]) == "FVC2002 DB1_B"
    # two competition years in one run: the release cannot be named from the path
    assert infer_source_label("fvc", [Path("/x/fvc2002/DB1_B"), Path("/x/fvc2004/DB2_B")]) is None


def test_several_sets_pool_into_one_summary_with_per_set_identities(tmp_path):
    base = _fvc(tmp_path, "DB1_B", "DB2_B", "DB3_B")
    assert _main(tmp_path, base, ["DB1_B", "DB2_B", "DB3_B"], "--run-name", "fvc-real") == 0
    s = json.loads((tmp_path / "out" / "fvc-real" / "summary.json").read_text())
    assert s["dataset"] == "fvc" and s["run"] == "fvc-real"
    assert s["source_label"] == "FVC2002 DB1_B–DB3_B"
    assert s["sets"] == ["DB1_B", "DB2_B", "DB3_B"] and s["synthetic"] is False
    # finger 101 of DB1_B and of DB2_B are different identities: 3 sets x 2 fingers
    assert s["counts"]["identities"] == 6 and s["counts"]["images"] == 12
    assert s["metrics"]["genuine_pairs"] == 6  # one pair per finger
    assert s["metrics"]["impostor_pairs"] == 60  # 66 pairs - 6 genuine
    # impostor pairs across sets are counted, so the doc can say how many there are
    assert s["counts"]["cross_set_impostor_pairs"] == 48  # 3 set-pairs x 4 x 4
    rows = (tmp_path / "out" / "fvc-real" / "scores.csv").read_text().splitlines()
    assert any(r.startswith("DB2_B/101_1.tif,") for r in rows)  # paths keep the set folder


def test_synthetic_set_is_not_pooled_with_real_sensors(tmp_path, capsys):
    base = _fvc(tmp_path, "DB1_B", "DB4_B")
    assert _main(tmp_path, base, ["DB1_B", "DB4_B"]) == 2
    err = capsys.readouterr().err
    assert "synthetic" in err and "DB4_B" in err
    assert not (tmp_path / "out").exists()


def test_parent_folder_holding_several_sets_is_refused(tmp_path, capsys):
    # collect_samples walks recursively: --path fvc2002 would pull DB4_B
    # (synthetic) into a run that only looks at the folder name "fvc2002"
    base = _fvc(tmp_path, "DB1_B", "DB4_B")
    rc = main(["--modality", "fingerprint", "--dataset", "fvc", "--path", str(base),
               "--out", str(tmp_path / "out")])
    assert rc == 2
    err = capsys.readouterr().err
    assert "DB1_B" in err and "DB4_B" in err and "--path" in err
    assert not (tmp_path / "out").exists()


def test_parent_folder_of_real_sets_only_is_refused_too(tmp_path, capsys):
    # the label and the set list come from --path names, so a parent folder
    # would be reported as "FVC2002 fvc2002" with no set named
    base = _fvc(tmp_path, "DB1_B", "DB2_B")
    rc = main(["--modality", "fingerprint", "--dataset", "fvc", "--path", str(base),
               "--out", str(tmp_path / "out")])
    assert rc == 2 and "DB2_B" in capsys.readouterr().err


def test_set_folder_nesting_another_set_is_refused(tmp_path, capsys):
    base = _fvc(tmp_path, "DB1_B")
    nested = base / "DB1_B" / "DB4_B"
    nested.mkdir()
    (nested / "101_1.tif").write_bytes(b"DB4_B:101")
    (nested / "101_2.tif").write_bytes(b"DB4_B:101")
    assert _main(tmp_path, base, ["DB1_B"]) == 2
    assert "DB4_B" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_plain_subfolders_inside_a_set_are_fine(tmp_path):
    base = _fvc(tmp_path, "DB1_B")
    (base / "DB1_B" / "extra").mkdir()
    assert _main(tmp_path, base, ["DB1_B"]) == 0


def test_synthetic_set_alone_is_marked_synthetic(tmp_path):
    base = _fvc(tmp_path, "DB4_B")
    assert _main(tmp_path, base, ["DB4_B"], "--run-name", "fvc-synthetic") == 0
    s = json.loads((tmp_path / "out" / "fvc-synthetic" / "summary.json").read_text())
    assert s["synthetic"] is True and s["source_label"] == "FVC2002 DB4_B"
    assert s["counts"]["cross_set_impostor_pairs"] == 0


def test_multi_path_needs_distinct_db_folders(tmp_path, capsys):
    a, b = tmp_path / "a" / "fvc2002" / "DB1_B", tmp_path / "b" / "fvc2002" / "DB1_B"
    for d in (a, b):
        d.mkdir(parents=True)
        (d / "101_1.tif").write_bytes(b"x")
    rc = main(["--modality", "fingerprint", "--dataset", "fvc", "--path", str(a), str(b),
               "--out", str(tmp_path / "out")])
    assert rc == 2 and "DB1_B" in capsys.readouterr().err  # would merge finger 101 of both


def _fp_summary(**extra):
    s = {
        "dataset": "fvc", "modality": "fingerprint", "engine_version": "fake/1",
        "generated_at": "2026-01-01T00:00:00+00:00", "source_folder": "fvc2002",
        "environment": {"python": "3.10.0", "platform": "Linux", "machine": "x86_64"},
        "counts": {"images": 16, "images_encoded": 16, "encode_failures": 0, "subjects": None,
                   "identities": 4, "cross_set_impostor_pairs": 0},
        "score_range": {"genuine": [5.0, 90.0], "impostor": [1.0, 12.0]},
        "metrics": summarize([5.0, 30.0, 60.0, 90.0], [1.0, 2.0, 8.0, 12.0], higher_is_better=True,
                             threshold=40.0),
    }
    for k, v in extra.items():
        if k == "cross":
            s["counts"]["cross_set_impostor_pairs"] = v
        else:
            s[k] = v
    return s


def test_doc_says_impostor_pairs_cross_sets_and_sensors():
    s = _fp_summary(run="fvc-real", sets=["DB1_B", "DB2_B", "DB3_B"], synthetic=False,
                    source_label="FVC2002 DB1_B–DB3_B", cross=3)
    block = render([s], commit="x")
    assert "FVC2002 DB1_B–DB3_B" in block
    assert "3 of the 4 impostor pairs" in block and "different sets" in block
    assert "synthetic" not in block.lower()


def test_doc_marks_synthetic_set_and_keeps_it_apart():
    real = _fp_summary(run="fvc-real", sets=["DB1_B", "DB2_B", "DB3_B"], synthetic=False,
                       source_label="FVC2002 DB1_B–DB3_B", cross=3)
    syn = _fp_summary(run="fvc-synthetic", sets=["DB4_B"], synthetic=True, source_label="FVC2002 DB4_B")
    block = render([syn, real], commit="x")
    assert block.count("### Fingerprint") == 2
    assert block.index("DB1_B–DB3_B") < block.index("— FVC2002 DB4_B")  # real-sensor block first
    assert "**Synthetic data" in block and "SFinGe" in block


def test_load_summaries_reads_each_run_folder(tmp_path):
    from perf_doc import load_summaries

    for run, syn in (("fvc-synthetic", True), ("fvc-real", False)):
        (tmp_path / run).mkdir()
        (tmp_path / run / "summary.json").write_text(json.dumps(_fp_summary(run=run, synthetic=syn)))
    assert [s["run"] for s in load_summaries(tmp_path)] == ["fvc-real", "fvc-synthetic"]
