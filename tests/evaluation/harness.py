"""Dataset-agnostic pairing + scoring for the TANIK evaluation harness.

A dataset is a folder plus a rule that maps each filename to a ``Sample``
(which identity it belongs to). From that the harness builds every genuine
pair (two samples of the same eye/finger) and every impostor pair (samples
of different eyes/fingers), encodes each image once through an engine that
satisfies ``tanik_inference.engines.BiometricEngine``, and scores the pairs
with the engine's own ``match``. Metrics live in ``metrics.py``.

Raw images are read into memory only for encoding and dropped; templates
stay in memory unless the caller (``run_evaluation.py``) chooses to cache
them under a gitignored results directory.

Identity = (subject, instance). For iris the instance is the eye side
("left"/"right"): a person's left and right irises are different biometric
identities, so a left-vs-right pair of the same person is an *impostor*
pair (Daugman 2004, "How iris recognition works", IEEE TCSVT 14(1)). For
fingerprints the instance is the finger.
"""

from __future__ import annotations

import asyncio
import itertools
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

log = logging.getLogger("tanik.evaluation")


@dataclass(frozen=True)
class Sample:
    """One image in a dataset, with the identity it belongs to."""

    path: Path
    subject: str
    instance: str  # eye side for iris, finger id for fingerprint
    encode_kwargs: Tuple[Tuple[str, str], ...] = field(default_factory=tuple)

    @property
    def identity(self) -> Tuple[str, str]:
        return (self.subject, self.instance)

    @property
    def key(self) -> str:
        return self.path.as_posix()


# A filename rule returns a Sample for files that belong to the dataset and
# None for files to skip (thumbnails, readme, .DS_Store ...).
SampleRule = Callable[[Path], Optional[Sample]]


def collect_samples(
    root: Path, rule: SampleRule, extensions: Iterable[str] = (".bmp", ".png", ".jpg", ".jpeg", ".tif", ".tiff")
) -> List[Sample]:
    """Walk ``root`` recursively and apply ``rule`` to every image file."""
    exts = {e.lower() for e in extensions}
    out: List[Sample] = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in exts:
            s = rule(p)
            if s is not None:
                out.append(s)
    return out


@dataclass(frozen=True)
class Pair:
    a: Sample
    b: Sample
    genuine: bool


def build_pairs(samples: Sequence[Sample]) -> Tuple[List[Pair], List[Pair]]:
    """All unordered pairs, split into (genuine, impostor).

    Every unordered pair is used once (no self-pairs, no (b, a) duplicate),
    which is the "all-vs-all" protocol. Symmetric matchers make the
    reverse comparison redundant.
    """
    genuine: List[Pair] = []
    impostor: List[Pair] = []
    for a, b in itertools.combinations(samples, 2):
        if a.identity == b.identity:
            genuine.append(Pair(a, b, True))
        else:
            impostor.append(Pair(a, b, False))
    return genuine, impostor


@dataclass
class EncodeResult:
    templates: Dict[str, bytes]  # sample.key -> template
    failures: Dict[str, str]  # sample.key -> engine error message


async def encode_all(
    engine, samples: Sequence[Sample], cache: Optional[Dict[str, bytes]] = None
) -> EncodeResult:
    """Encode each sample once. ``cache`` (key -> template) skips known ones."""
    templates: Dict[str, bytes] = dict(cache or {})
    failures: Dict[str, str] = {}
    for i, s in enumerate(samples, 1):
        if s.key in templates:
            continue
        tpl, err = await engine.encode(s.path.read_bytes(), **dict(s.encode_kwargs))
        if tpl is None:
            failures[s.key] = err or "unknown encode failure"
        else:
            templates[s.key] = tpl
        if i % 25 == 0:
            log.info("encoded %d/%d (%d failures)", i, len(samples), len(failures))
    return EncodeResult(templates=templates, failures=failures)


async def score_pairs(
    engine,
    pairs: Sequence[Pair],
    templates: Dict[str, bytes],
    cache: Optional[Dict[Tuple[str, str], float]] = None,
) -> List[Tuple[Pair, float]]:
    """Score pairs whose both sides encoded. Pairs with a failed side are
    dropped here; the caller reports failure-to-enrol separately."""
    cache = cache if cache is not None else {}
    out: List[Tuple[Pair, float]] = []
    for p in pairs:
        if p.a.key not in templates or p.b.key not in templates:
            continue
        ck = (p.a.key, p.b.key)
        if ck not in cache:
            cache[ck] = float(await engine.match(templates[p.a.key], templates[p.b.key]))
        out.append((p, cache[ck]))
    return out


def run(engine, samples: Sequence[Sample]) -> Dict[str, object]:
    """Convenience sync entry point: encode, pair, score.

    Returns ``{"samples", "encode_failures", "genuine", "impostor"}`` where
    ``genuine``/``impostor`` are lists of ``(Pair, score)``.
    """

    async def _go():
        enc = await encode_all(engine, samples)
        gen, imp = build_pairs(samples)
        return {
            "samples": list(samples),
            "encode_failures": enc.failures,
            "genuine": await score_pairs(engine, gen, enc.templates),
            "impostor": await score_pairs(engine, imp, enc.templates),
        }

    return asyncio.run(_go())
