"""Dataset adapters: filename -> ``Sample`` rules for each supported dataset.

Each adapter only parses layout (file and folder names). It never opens an
image, so it can be tested on a folder of empty files. ``run_evaluation.py``
picks an adapter with ``--dataset <name>`` via ``ADAPTERS``.

Supported layouts
-----------------
mmu
    MMU1 iris database (Multimedia University, Malaysia). Accepts both the
    original layout ``<n>/left/aeval1.bmp`` / ``<n>/right/aevar1.bmp`` and the
    flattened copy in ``notebooks/data/mmu`` (``subj_aeva_aeval1.bmp``). The
    stem ends in ``<subject><l|r><capture>``; ``l``/``r`` is the eye side.
worldcoin
    The three open-iris demo images (Worldcoin public S3). Accepts the cached
    test-fixture names ``subject_<id>_<capture>.png`` and the original S3 names
    ``example_orb_image_<1|2|3>.png`` (1 and 2 are the same subject, 3 is a
    different one, as in open-iris ``colab/MatchingEntities.ipynb``).
fvc
    FVC2000/2002/2004 ``DB*_B`` fingerprint sets: ``<finger>_<impression>.tif``
    (e.g. ``101_3.tif``). Each finger id is its own identity. When the parent
    folder is named like ``DB1_B`` the folder name is prefixed to the finger
    id, so finger 101 of DB1 and finger 101 of DB2 never merge. The harness
    takes each DB*_B set as its own ``--path`` and refuses a folder holding
    several sets (``run_evaluation.stray_fvc_sets``), so the synthetic DB4
    cannot slip into a real-sensor run.
polyu
    PolyU Cross-Spectral Iris (gated; access pending). The exact file names of
    the delivered archive are not known until access is granted, so the
    adapter accepts two plain layouts and documents them in
    ``docs/datasets.md``: ``<subject>_<L|R>_<capture>.<ext>`` anywhere under
    the folder (``-`` also accepted as separator), or
    ``<subject>/<L|R|left|right>/<capture>.<ext>``. If one of the three
    folders above the file is named ``VIS``/``visible`` the file is skipped:
    open-iris is trained on NIR images, so the default run is NIR only and a
    cross-spectral run is a separate, later evaluation. ``NIR`` folders are
    accepted.
casia
    CASIA-Iris (gated; not yet requested). CASIA-IrisV4 names
    ``S<subset><subject><L|R><capture>.jpg`` (e.g. ``S1001L01.jpg``, subset 1
    = Interval, 2 = Lamp, 5 = Thousand); the subset digit is part of the
    identity so subsets never merge. CASIA-IrisV1 names
    ``<eye-class>_<session>_<capture>.bmp`` (e.g. ``001_1_1.bmp``) carry no
    eye side: each class is one eye, encoded as ``"left"`` like the
    Worldcoin fixtures.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

from harness import Sample, SampleRule

# --- MMU -------------------------------------------------------------------

_MMU_FLAT_PREFIX = re.compile(r"^subj_[^_]+_")
_MMU_STEM = re.compile(r"^(?P<subject>[a-z]+)(?P<eye>[lr])(?P<capture>\d+)$", re.IGNORECASE)
_EYE = {"l": "left", "r": "right"}


def mmu_rule(path: Path) -> Optional[Sample]:
    stem = _MMU_FLAT_PREFIX.sub("", path.stem)
    m = _MMU_STEM.match(stem)
    if m is None:
        return None
    eye = _EYE[m.group("eye").lower()]
    return Sample(
        path=path,
        subject=m.group("subject").lower(),
        instance=eye,
        encode_kwargs=(("eye_side", eye), ("image_id", path.stem)),
    )


# --- Worldcoin demo fixtures -------------------------------------------------

_WLD_FIXTURE = re.compile(r"^subject_(?P<subject>[A-Za-z0-9]+)_(?P<capture>[A-Za-z0-9]+)$")
_WLD_ORIGINAL = re.compile(r"^example_orb_image_(?P<n>\d+)$")
_WLD_ORIGINAL_SUBJECT = {"1": "1", "2": "1", "3": "2"}


def worldcoin_rule(path: Path) -> Optional[Sample]:
    m = _WLD_FIXTURE.match(path.stem)
    if m is not None:
        subject = m.group("subject")
    else:
        m = _WLD_ORIGINAL.match(path.stem)
        if m is None or m.group("n") not in _WLD_ORIGINAL_SUBJECT:
            return None
        subject = _WLD_ORIGINAL_SUBJECT[m.group("n")]
    # The demo images carry no eye-side label; open-iris's own demo encodes
    # them all as "left", so we do the same and treat each subject as one eye.
    return Sample(
        path=path,
        subject=subject,
        instance="left",
        encode_kwargs=(("eye_side", "left"), ("image_id", path.stem)),
    )


# --- FVC DB*_B ---------------------------------------------------------------

_FVC_STEM = re.compile(r"^(?P<finger>\d+)_(?P<impression>\d+)$")
_FVC_DB_DIR = re.compile(r"^DB\d+_[AB]$", re.IGNORECASE)


def fvc_rule(path: Path) -> Optional[Sample]:
    m = _FVC_STEM.match(path.stem)
    if m is None:
        return None
    finger = m.group("finger")
    parent = path.parent.name
    subject = f"{parent}:{finger}" if _FVC_DB_DIR.match(parent) else finger
    return Sample(path=path, subject=subject, instance="finger")


# --- PolyU Cross-Spectral Iris ----------------------------------------------

_POLYU_STEM = re.compile(r"^(?P<subject>\d+)[_-](?P<eye>[LR])[_-](?P<capture>\d+)$", re.IGNORECASE)
_POLYU_EYE_DIR = {"l": "left", "r": "right", "left": "left", "right": "right"}
_VISIBLE_DIRS = {"vis", "visible"}


def polyu_rule(path: Path) -> Optional[Sample]:
    if any(part.lower() in _VISIBLE_DIRS for part in path.parts[-4:-1]):
        return None
    m = _POLYU_STEM.match(path.stem)
    if m is not None:
        subject, eye = m.group("subject"), _EYE[m.group("eye").lower()]
    else:
        eye = _POLYU_EYE_DIR.get(path.parent.name.lower())
        subject = path.parent.parent.name
        if eye is None or not subject.isdigit() or not path.stem.isdigit():
            return None
    subject = subject.lstrip("0") or "0"  # "007" and "7" are the same subject
    return Sample(
        path=path,
        subject=subject,
        instance=eye,
        encode_kwargs=(("eye_side", eye), ("image_id", path.stem)),
    )


# --- CASIA-Iris --------------------------------------------------------------

_CASIA_V4 = re.compile(r"^S(?P<subset>\d)(?P<subject>\d{3,4})(?P<eye>[LR])(?P<capture>\d{2})$", re.IGNORECASE)
_CASIA_V1 = re.compile(r"^(?P<eye_class>\d{3})_(?P<session>\d)_(?P<capture>\d)$")


def casia_rule(path: Path) -> Optional[Sample]:
    m = _CASIA_V4.match(path.stem)
    if m is not None:
        subject = f"S{m.group('subset')}:{m.group('subject')}"
        eye = _EYE[m.group("eye").lower()]
    else:
        m = _CASIA_V1.match(path.stem)
        if m is None:
            return None
        subject = f"V1:{m.group('eye_class')}"
        eye = "left"  # V1 has no eye-side label; one class = one eye
    return Sample(
        path=path,
        subject=subject,
        instance=eye,
        encode_kwargs=(("eye_side", eye), ("image_id", path.stem)),
    )


# --- registry ----------------------------------------------------------------


@dataclass(frozen=True)
class Adapter:
    name: str
    modality: str  # "iris" | "fingerprint"
    rule: SampleRule
    extensions: Tuple[str, ...]
    # False when filenames carry no person id (FVC: finger ids only, and the
    # sets do not say which fingers share a person) -> subjects "not labelled".
    labels_persons: bool = True
    # "public": downloadable with no form, login or signed licence (the only
    # sets the generated doc may call "public with no signed agreement").
    # "gated": licence/registration required. Defaults to gated so a new
    # adapter is never described as public by accident.
    access: str = "gated"


ADAPTERS: Dict[str, Adapter] = {
    "mmu": Adapter("mmu", "iris", mmu_rule, (".bmp",), access="public"),
    "worldcoin": Adapter("worldcoin", "iris", worldcoin_rule, (".png",), access="public"),
    "fvc": Adapter("fvc", "fingerprint", fvc_rule, (".tif", ".tiff", ".bmp", ".png"), labels_persons=False,
                   access="public"),
    "polyu": Adapter("polyu", "iris", polyu_rule, (".bmp", ".jpg", ".jpeg", ".png", ".tif", ".tiff")),
    "casia": Adapter("casia", "iris", casia_rule, (".jpg", ".jpeg", ".bmp")),
}
