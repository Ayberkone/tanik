"""perf_doc: the generated block of docs/performance.md, from fake summaries."""

import json
from pathlib import Path

import pytest

from metrics import summarize
import perf_doc
from perf_doc import BEGIN, END, load_summaries, render, replace_block, separation, write_doc
from run_evaluation import main, parse_args


def _summary(dataset, modality, genuine, impostor, *, higher, threshold, identities=4):
    return {
        "dataset": dataset,
        "modality": modality,
        "engine_version": "fake/1",
        "generated_at": "2026-01-01T00:00:00+00:00",
        "source_folder": "DB9_B",
        "environment": {"python": "3.10.0", "platform": "Linux", "machine": "x86_64"},
        "counts": {"images": 16, "images_encoded": 16, "encode_failures": 0, "subjects": identities,
                   "identities": identities},
        "score_range": {"genuine": [min(genuine), max(genuine)], "impostor": [min(impostor), max(impostor)]},
        "metrics": summarize(genuine, impostor, higher_is_better=higher, threshold=threshold),
    }


SEPARATED_IRIS = _summary("mmu", "iris", [0.1, 0.2, 0.28], [0.41, 0.45, 0.5], higher=False, threshold=0.37)
OVERLAP_FP = _summary("fvc", "fingerprint", [5.0, 30.0, 60.0, 90.0], [1.0, 2.0, 8.0, 12.0],
                      higher=True, threshold=40.0)


def test_separation_detected_both_directions():
    assert separation(SEPARATED_IRIS) == (0.28, 0.41)
    assert separation(OVERLAP_FP) is None
    fp_sep = _summary("fvc", "fingerprint", [50.0, 60.0], [1.0, 9.0], higher=True, threshold=40.0)
    assert separation(fp_sep) == (50.0, 9.0)


def test_render_states_counts_intervals_and_preliminary():
    block = render([SEPARATED_IRIS, OVERLAP_FP], commit="abc1234")
    assert block.startswith(BEGIN) and block.endswith(END)
    assert block.count("Preliminary — small public set") == 2
    assert "rule of 3" not in block  # 3/n is meaningless below ~30 trials
    assert "0 / 3 = 0 %" in block  # FAR / FRR cells: errors / trials
    assert "do not overlap" in block and "0.280" in block and "0.410" in block
    assert "FAR at FRR" in block  # only for the overlapping set
    assert "folder `DB9_B`" in block and "abc1234" in block
    assert "not independent" in block
    assert "### Fused" in block and "TBD" in block


def test_rule_of_three_shown_for_zero_errors_with_enough_trials():
    s = _summary("mmu", "iris", [0.1] * 40, [0.5] * 100, higher=False, threshold=0.37)
    assert "rule of 3: ≤ 3.00 %" in render([s], commit="x")  # 3 / 100 impostor pairs


def test_unmeasured_modality_stays_tbd():
    block = render([SEPARATED_IRIS], commit="x")
    assert "### Fingerprint\n\nTBD — no measured run yet." in block


def test_replace_block_is_idempotent_and_keeps_surroundings():
    doc = f"head\n{BEGIN}\nOLDCONTENT\n{END}\ntail TBD\n"
    block = render([SEPARATED_IRIS], commit="x")
    once = replace_block(doc, block)
    assert once.startswith("head\n") and once.endswith("\ntail TBD\n") and "OLDCONTENT" not in once
    assert replace_block(once, block) == once
    with pytest.raises(ValueError):
        replace_block("no markers", block)


def _results(tmp_path: Path) -> Path:
    root = tmp_path / "results"
    for s in (OVERLAP_FP, SEPARATED_IRIS):
        (root / s["dataset"]).mkdir(parents=True)
        (root / s["dataset"] / "summary.json").write_text(json.dumps(s))
    (root / "jars").mkdir()  # non-dataset folders are ignored
    return root


def test_load_summaries_orders_iris_first(tmp_path):
    assert [s["dataset"] for s in load_summaries(_results(tmp_path))] == ["mmu", "fvc"]


def test_write_doc_cli_alone(tmp_path):
    doc = tmp_path / "performance.md"
    doc.write_text(f"pre\n{BEGIN}\n{END}\npost\n")
    assert main(["--write-doc", "--out", str(_results(tmp_path)), "--doc", str(doc)]) == 0
    text = doc.read_text()
    assert "### Iris — MMU1 iris" in text and "### Fingerprint — FVC fingerprint" in text
    assert text.startswith("pre\n") and text.endswith("post\n")


def test_run_args_required_without_write_doc():
    with pytest.raises(SystemExit):
        parse_args(["--modality", "iris"])
    with pytest.raises(SystemExit):
        parse_args(["--write-doc", "--modality", "iris"])


def test_threshold_sanity_separated_default_inside_gap():
    block = render([SEPARATED_IRIS], commit="x")
    assert "Threshold sanity — service default 0.370" in block
    assert "inside the gap" in block
    assert "0.090 from the genuine side, 0.040 from the impostor side" in block
    assert "**Default unchanged.**" in block and "`placeholder`" in block


def test_threshold_sanity_separated_default_outside_gap():
    s = _summary("mmu", "iris", [0.1, 0.2], [0.30, 0.45], higher=False, threshold=0.37)
    assert "outside the gap" in render([s], commit="x")


def test_threshold_sanity_overlap_reports_eer_tradeoff_and_resolution():
    block = render([OVERLAP_FP], commit="x")
    assert "The EER threshold on this set is ≈" in block
    assert "stricter than the EER point" in block  # default 40 > EER threshold
    assert "beyond every impostor score" in block  # max impostor 12 < 40
    assert "can resolve" not in block  # 4 impostor pairs: rule of 3 meaningless


def test_threshold_sanity_resolution_with_enough_impostors():
    s = _summary("fvc", "fingerprint", [50.0] * 10, [1.0] * 100, higher=True, threshold=40.0)
    assert "can resolve is roughly 3.00 % (rule of 3)" in render([s], commit="x")


def test_threshold_sanity_looser_default():
    s = _summary("fvc", "fingerprint", [5.0, 30.0, 60.0, 90.0], [1.0, 2.0, 8.0, 12.0],
                 higher=True, threshold=3.0)
    block = render([s], commit="x")
    assert "looser than the EER point" in block
    assert "beyond every impostor score" not in block


def test_fvc_heading_names_the_competition_year():
    labelled = dict(OVERLAP_FP, source_label="FVC2002 DB1_B")
    assert "### Fingerprint — FVC fingerprint `DB*_B` sample set — FVC2002 DB1_B\n" in render([labelled], commit="x")
    # An older summary without the release must not pass for a known year.
    assert "competition year not recorded" in render([OVERLAP_FP], commit="x")


def test_unlabelled_subjects_are_not_printed_as_a_count():
    s = dict(OVERLAP_FP, source_label="FVC2002 DB1_B")
    s["counts"] = dict(s["counts"], subjects=None)
    block = render([s], commit="x")
    assert "| Subjects / identities | not labelled" in block
    assert "two fingers of one person" in block
    # An old FVC summary that stored the finger count as "subjects" is still not a person count.
    old = dict(OVERLAP_FP, source_label="FVC2002 DB1_B")
    assert "| Subjects / identities | not labelled" in render([old], commit="x")


def test_labelled_subjects_still_counted():
    block = render([SEPARATED_IRIS], commit="x")
    assert "not labelled" not in block
    assert "two fingers of one person" not in block


def test_docs_do_not_call_generated_performance_doc_a_skeleton():
    """R3: once performance.md carries the generated block, no doc under docs/
    may still describe it as a skeleton / all-TBD (update docs whose claim a
    change invalidates). Historical logs (CHANGELOG, ROADMAP) and the untracked
    docs/private/ folder are out of scope."""
    repo = Path(__file__).resolve().parents[2]
    perf = repo / "docs" / "performance.md"
    assert BEGIN in perf.read_text(encoding="utf-8")
    stale = []
    for md in sorted((repo / "docs").rglob("*.md")):
        if "private" in md.relative_to(repo / "docs").parts:
            continue
        for n, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            low = line.lower()
            if "performance.md" in low and ("skeleton" in low or "every cell is `tbd`" in low):
                stale.append(f"{md.relative_to(repo)}:{n}")
    assert not stale, f"stale performance.md description: {stale}"


def test_gated_set_is_not_called_public():
    """R4: a PolyU/CASIA run must not be published under 'public, no signed agreement'."""
    gated = _summary("polyu", "iris", [0.1, 0.2, 0.28], [0.41, 0.45, 0.5], higher=False, threshold=0.37)
    out = render([gated, OVERLAP_FP], commit="abc1234")
    polyu_section = out.split("### Iris")[1].split("### Fingerprint")[0]
    assert "small public set" not in polyu_section
    assert "gated set, used under its licence" in polyu_section
    assert "not the held-out" in polyu_section
    assert "far too few to move" not in polyu_section
    assert "not a held-out calibration split" in polyu_section
    assert "(small public sets)" not in out
    assert "public with no signed agreement — FVC" in out
    assert "gated, used under their licences — PolyU" not in out  # label falls back to the key
    assert "gated, used under their licences — polyu" in out
    # the public FVC set keeps its own public label
    assert "Preliminary — small public set." in out.split("### Fingerprint")[1]


def test_unknown_dataset_access_is_not_guessed():
    other = _summary("someset", "iris", [0.1, 0.2], [0.41, 0.5], higher=False, threshold=0.37)
    out = render([other], commit="abc1234")
    assert "small public set" not in out
    assert "access terms are not recorded" in out


def test_all_public_keeps_public_heading():
    out = render([SEPARATED_IRIS, OVERLAP_FP], commit="abc1234")
    assert "## Preliminary measured results (small public sets)" in out
    assert "gated set, used under" not in out


def test_every_adapter_declares_access():
    from adapters import ADAPTERS
    assert {k for k, a in ADAPTERS.items() if a.access == "public"} == {"mmu", "worldcoin", "fvc"}
    assert all(a.access in ("public", "gated") for a in ADAPTERS.values())


def test_interval_bounds_round_outward():
    # 3/96 = 3.125 %: an upper bound must not print as 3.12 % (looks tighter than computed)
    assert perf_doc._pct(3 / 96, "upper") == "3.13 %"
    assert perf_doc._pct(0.14247, "upper") == "14.25 %"
    assert perf_doc._pct(0.088649, "lower") == "8.86 %"
    assert perf_doc._pct(0.00104166, "upper") == "0.105 %"
    # exact values are not pushed a step by float noise
    assert perf_doc._pct(0.125, "upper") == "12.50 %"
    assert perf_doc._pct(0.125, "lower") == "12.50 %"
    # point estimates keep ordinary rounding
    assert perf_doc._pct(0.125) == "12.50 %"
