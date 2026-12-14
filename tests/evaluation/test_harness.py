"""Pairing + scoring logic with a fake engine — no images, no open-iris."""

from pathlib import Path
from typing import Optional

from harness import Sample, build_pairs, collect_samples, run


def _s(subject: str, instance: str, n: int) -> Sample:
    return Sample(path=Path(f"/fake/{subject}{instance}{n}.bmp"), subject=subject, instance=instance)


def test_build_pairs_counts_and_left_right_is_impostor():
    # 2 subjects x 2 eyes x 3 images = 12 samples -> C(12,2) = 66 pairs.
    samples = [_s(sub, eye, i) for sub in "ab" for eye in ("L", "R") for i in range(3)]
    gen, imp = build_pairs(samples)
    # genuine: 4 identities x C(3,2) = 12
    assert len(gen) == 12
    assert len(imp) == 66 - 12
    # the same person's left vs right eye is an impostor pair
    assert any(p.a.subject == p.b.subject and p.a.instance != p.b.instance for p in imp)
    assert all(p.a.identity == p.b.identity for p in gen)


class FakeEngine:
    """Template = identity string; score 0.1 for same identity else 0.5.
    One image path containing 'bad' fails to encode."""

    name = "fake"

    def __init__(self):
        self.encodes = 0

    async def encode(self, image_bytes: bytes, **kwargs):
        self.encodes += 1
        if image_bytes == b"bad":
            return None, "segmentation failed"
        return image_bytes, None

    async def match(self, probe: bytes, gallery: bytes) -> float:
        return 0.1 if probe == gallery else 0.5


def test_run_encodes_once_drops_failed_samples(tmp_path):
    for sub in ("a", "b"):
        for i in range(2):
            (tmp_path / f"{sub}_{i}.bmp").write_bytes(sub.encode())
    (tmp_path / "a_9.bmp").write_bytes(b"bad")
    (tmp_path / "notes.txt").write_text("ignored")

    def rule(p: Path) -> Optional[Sample]:
        sub, _ = p.stem.split("_")
        return Sample(path=p, subject=sub, instance="left", encode_kwargs=(("eye_side", "left"),))

    samples = collect_samples(tmp_path, rule)
    assert len(samples) == 5  # txt skipped
    eng = FakeEngine()
    out = run(eng, samples)
    assert eng.encodes == 5
    assert list(out["encode_failures"].values()) == ["segmentation failed"]
    # 4 good samples: genuine a0-a1, b0-b1 ; impostor 4 cross pairs
    assert [s for _, s in out["genuine"]] == [0.1, 0.1]
    assert sorted(s for _, s in out["impostor"]) == [0.5] * 4
