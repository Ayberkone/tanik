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
    id, so pointing the harness at a folder holding several DBs does not merge
    finger 101 of DB1 with finger 101 of DB2.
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


# --- registry ----------------------------------------------------------------


@dataclass(frozen=True)
class Adapter:
    name: str
    modality: str  # "iris" | "fingerprint"
    rule: SampleRule
    extensions: Tuple[str, ...]


ADAPTERS: Dict[str, Adapter] = {
    "mmu": Adapter("mmu", "iris", mmu_rule, (".bmp",)),
    "worldcoin": Adapter("worldcoin", "iris", worldcoin_rule, (".png",)),
    "fvc": Adapter("fvc", "fingerprint", fvc_rule, (".tif", ".tiff", ".bmp", ".png")),
}
