"""Adapter layout parsing on tiny fake folders of empty files (no images)."""

from pathlib import Path

import pytest

from adapters import ADAPTERS, fvc_rule, mmu_rule, worldcoin_rule
from harness import build_pairs, collect_samples


def _touch(root: Path, *rels: str) -> None:
    for rel in rels:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"")


def test_adapter_mmu_flat_layout(tmp_path):
    _touch(
        tmp_path,
        "subj_aeva_aeval1.bmp", "subj_aeva_aeval2.bmp",
        "subj_bryan_bryanl1.bmp", "subj_bryan_bryanr1.bmp",
        ".DS_Store", "readme.txt", "Thumbs.db",
    )
    a = ADAPTERS["mmu"]
    samples = collect_samples(tmp_path, a.rule, a.extensions)
    assert [(s.subject, s.instance) for s in samples] == [
        ("aeva", "left"), ("aeva", "left"), ("bryan", "left"), ("bryan", "right"),
    ]
    assert dict(samples[3].encode_kwargs)["eye_side"] == "right"
    gen, imp = build_pairs(samples)
    assert len(gen) == 1  # aeval1-aeval2 only; bryan l vs r is an impostor pair
    assert len(imp) == 5


def test_adapter_mmu_original_nested_layout(tmp_path):
    _touch(tmp_path, "1/left/aeval1.bmp", "1/right/aevar3.bmp", "46/left/paull2.bmp")
    samples = collect_samples(tmp_path, mmu_rule, (".bmp",))
    assert sorted((s.subject, s.instance) for s in samples) == [
        ("aeva", "left"), ("aeva", "right"), ("paul", "left"),
    ]


@pytest.mark.parametrize("name", ["aeval.bmp", "l1.bmp", "aevax1.bmp", "subj_aeva_.bmp"])
def test_adapter_mmu_rejects_non_matching(name):
    assert mmu_rule(Path(name)) is None


def test_adapter_worldcoin_fixture_and_original_names(tmp_path):
    _touch(
        tmp_path,
        "cache/subject_1_a.png", "cache/subject_1_b.png", "cache/subject_2_a.png",
        "s3/example_orb_image_1.png", "s3/example_orb_image_2.png", "s3/example_orb_image_3.png",
        "s3/example_orb_image_9.png", "s3/other.png",
    )
    samples = collect_samples(tmp_path, worldcoin_rule, (".png",))
    assert len(samples) == 6
    gen, imp = build_pairs([s for s in samples if s.path.parent.name == "s3"])
    assert (len(gen), len(imp)) == (1, 2)
    assert all(dict(s.encode_kwargs)["eye_side"] == "left" for s in samples)


def test_adapter_fvc_db_b_layout(tmp_path):
    # FVC DB*_B: 10 fingers x 8 impressions; use 2 fingers x 3 here.
    _touch(tmp_path, *(f"DB1_B/{f}_{i}.tif" for f in (101, 102) for i in (1, 2, 3)))
    _touch(tmp_path, "DB2_B/101_1.tif", "DB1_B/index.html", "DB1_B/101.tif")
    samples = collect_samples(tmp_path, ADAPTERS["fvc"].rule, ADAPTERS["fvc"].extensions)
    assert len(samples) == 7
    ids = {s.subject for s in samples}
    assert ids == {"DB1_B:101", "DB1_B:102", "DB2_B:101"}  # DB2 finger 101 is not DB1's
    gen, imp = build_pairs(samples)
    assert len(gen) == 2 * 3  # C(3,2) per DB1 finger
    assert len(imp) == 21 - 6
    assert ADAPTERS["fvc"].modality == "fingerprint"


def test_adapter_fvc_without_db_folder_uses_bare_finger_id():
    s = fvc_rule(Path("/data/fvc/105_7.tif"))
    assert s is not None and s.subject == "105" and s.encode_kwargs == ()
