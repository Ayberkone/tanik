# Datasets

Every biometric dataset referenced anywhere in this repo, with its source, license, and access conditions. Biometric data is personal data; the provenance matters.

**This document grows as datasets are added.** The Phase 3 evaluation work formalises the dataset list once `#11` (PolyU Cross-Spectral Iris — primary; ND-CVRL parallel honest-ask) and the FVC-style fingerprint set land — that's when FAR/FRR measurement starts depending on a documented composition.

## Principle

- No proprietary or privately-obtained biometric data, ever.
- No dataset images are redistributed through this repository. `notebooks/data/` is gitignored; images are downloaded from their authoritative sources.
- Every dataset is named, sourced, and credited. Papers that introduced the dataset are cited where relevant.
- Retention: if a dataset owner asks, we remove all references and cease use. No data outlives its terms.

## In use

### MMU Iris Database (Multimedia University, Malaysia)

- **Composition used in Phase 0:** 16 images across 4 subjects (`0`, `1`, `2`, `3` — left-eye captures). Grayscale, 320×240, near-infrared, BMP.
- **Primary source:** Multimedia University's original distribution page (historically `pesona.mmu.edu.my/~ccteo/`; intermittently available).
- **Phase 0 is fetched from:** `https://github.com/emrealtann/IrisRecognition` (MIT-licensed) as a practical mirror of the MMU1 set. The upstream repository credits Multimedia University; TANIK does not claim the data.
- **License / terms:** MMU is distributed for academic research. No commercial use. No redistribution from the MMU project itself — TANIK references but does not host the images.
- **Role here:** Phase 0 teaching notebook, and since Phase 3 `#43` the preliminary iris smoke-test set in `docs/performance.md` (generated block, labelled preliminary with N and 95 % intervals). Too small (4 identities, left eyes only) to calibrate thresholds or claim accuracy. Run: `run_evaluation.py --modality iris --dataset mmu --path <mmu folder>`, then `--write-doc`.

## Planned (access in progress)

### PolyU Cross-Spectral Iris Database (Hong Kong PolyU — primary)

- **Composition:** 12,540 iris images from 209 subjects, **NIR + visible captured simultaneously** (paired cross-spectral). Hosted by Prof. Ajay Kumar at the PolyU Biometric Research Centre.
- **Status:** Application submitted via the public web form 2026-04-26; reply pending. Access guide: `docs/polyu-iris-access.md`. Outreach text: `docs/outreach/polyu-iris-request.md`.
- **Purpose:** Phase 3 FAR/FRR evaluation (`#11` → `#43`). Solo-author-friendly (web-form application, no institutional gate); paired NIR+visible opens a follow-up cross-spectral evaluation path.
- **Delivery:** Direct link from PolyU after approval.
- **Storage:** outside the repo (suggested `~/datasets/polyu-cross-spectral/`); never committed.
- **License terms:** non-commercial research only; no redistribution; cite Ramaiah & Kumar 2017 in any publication using the dataset.
- **Harness plug-in (ready, untested on real files):** `--dataset polyu`. The exact file names of the delivered archive are unknown until access is granted, so the adapter accepts two plain layouts; if the archive uses neither, rename/symlink into one of them (or extend `polyu_rule` in `tests/evaluation/adapters.py`) — files that match neither are skipped, so check the image count in `summary.json` against the expected total.
  - flat: `<subject>_<L|R>_<capture>.<ext>` anywhere under the folder (`-` also works as the separator), e.g. `NIR/001_L_01.bmp`;
  - nested: `<subject>/<L|R|left|right>/<capture>.<ext>`, e.g. `007/L/1.bmp`.
  - Leading zeros in the subject id are ignored. Files under a `VIS`/`visible` folder are skipped: open-iris is trained on NIR images, so the first run is NIR only; a cross-spectral (VIS vs NIR) run is a separate evaluation.
  - Command: `PYTHONPATH=apps/inference .venv/bin/python tests/evaluation/run_evaluation.py --modality iris --dataset polyu --path ~/datasets/polyu-cross-spectral --out tests/evaluation/results`, then `--write-doc`. All-vs-all on the full set is about 78.6 million pairs (12,540 images), which at the roughly 5 ms per pair seen on the MMU run (0.6 s for 120 pairs) would take days and make the JSON score cache very large; for a first pass use `--limit` or point `--path` at a subject subset, and report that subset size.

### ND-IRIS-0405 (University of Notre Dame — superseded as primary)

- **Composition:** 64,980 NIR iris images from 356 subjects (712 unique irises), captured at the University of Notre Dame between January 2004 and May 2005.
- **Status:** Re-reading the licence on 2026-04-26 surfaced a hard institutional-signature wall (no individuals, no Gmail) — not navigable for unaffiliated solo authors. Honest-ask email sent in parallel to `[email removed]` (`docs/outreach/nd-iris-independent-author.md`); **REFUSED 2026-07-17** — ND-CVRL replied declining access (compliance office + Office of General Counsel; no path for unaffiliated authors). Door closed unless an institutional sponsor materialises. License agreement (for reference): <https://cvrl.nd.edu/media/django-summernote/2018-09-19/397132ea-96bd-4f41-b796-7ffd63021e41.pdf>. Step-by-step author-side guide at `docs/nd-iris-0405-access.md`. Earlier outreach in `docs/outreach/nd-iris-request.md`.
- **Purpose if access opens:** larger scale than PolyU; would be added as a parallel evaluation set, not a replacement.
- **Delivery:** Globus transfer after ND-CVRL approval.
- **Storage:** outside the repo (suggested `~/datasets/nd-iris-0405/`); never committed.
- **Citation requirement:** publications and public reports using this dataset must cite the paper named in the license agreement.

### CASIA-Iris (Institute of Automation, Chinese Academy of Sciences) — fallback

- **Status:** Not yet requested. Site (`biometrics.idealtest.org`) intermittently unreachable from multiple networks during 2026-04-26 testing. Outreach draft ready (`docs/outreach/casia-iris-request.md`); send if/when site becomes reachable and PolyU has not delivered.
- **Access:** Formal request via CASIA's biometrics group.
- **Harness plug-in (ready, untested on real files):** `--dataset casia`. Expected names:
  - CASIA-IrisV4: `S<subset><subject><L|R><capture>.jpg`, e.g. `CASIA-Iris-Interval/001/L/S1001L01.jpg` (subset 1 = Interval, 2 = Lamp, 5 = Thousand). The subset digit is part of the identity, so subject 001 of Lamp never merges with subject 001 of Interval; point `--path` at one subset folder to evaluate it alone.
  - CASIA-IrisV1: `<eye-class>_<session>_<capture>.bmp`, e.g. `001_1_2.bmp`. V1 has no eye-side label: each class is one eye, encoded as `left` (same choice as the Worldcoin fixtures). V1's pupils were manually edited by its makers, which makes segmentation unrealistically easy — do not use V1 numbers as an accuracy claim.
  - Command: `... run_evaluation.py --modality iris --dataset casia --path <subset folder> --out tests/evaluation/results`, then `--write-doc`. Names that match neither pattern are skipped; check the image count in `summary.json`.

### UBIRIS.v2 (University of Beira Interior) — fallback

- **Status:** Noted as a no-gate backup. Non-cooperative / visible-light captures; complements PolyU's NIR+visible if cross-condition testing is added. Only pursue if PolyU and ND-CVRL both refuse.

## Excluded

### UCI / Fisher "Iris" dataset

- **Excluded for a specific reason:** despite the name, this is the Fisher iris *flower* classification dataset (1936), not iris biometrics. Any occurrence of it in this repo would be a mistake.

## Fingerprint datasets

### NIST MINEX III validation imagery

- **Composition used in Phase 2 tests:** six grayscale plain-impression images sampled from `usnistgov/minex/minexiii/validation/validation_imagery_raw`. Three from subject `a001` (right index, right middle, right ring) and three from subject `a002` (right index, right middle, left index). Sufficient for "different fingers do not match" assertions; not sufficient for "same finger matches an independent capture", because the MINEX validation set ships only one impression per finger.
- **Format:** 8-bit raw grayscale (`.gray`), 500 dpi, dimensions vary per image (width/height encoded in `minexiii_validation_data.h`). Converted to PNG in the test fixture before being passed to SourceAFIS.
- **Primary source:** https://github.com/usnistgov/minex/tree/master/minexiii/validation/validation_imagery_raw
- **License / terms:** NIST works are not subject to copyright (17 USC §105) and are in the U.S. public domain. Royalty-free worldwide redistribution and modification, with attribution to NIST. License text: https://github.com/usnistgov/minex/blob/master/LICENSE.md
- **Role here:** Phase 2 binding + discrimination tests for the SourceAFIS / JPype engine. The `tests/conftest.py` `fingerprint_bytes` fixture downloads these into a gitignored cache (`tests/fixtures/_cache/`) on first run, mirroring the iris-fixture pattern. They are **not redistributed via this repository**.
- **Out of scope here:** MINEX validation has no within-finger pairs, so Phase 3 evaluation cannot use it for genuine-vs-impostor scoring. That dataset (FVC-style or similar with multiple impressions per finger) is captured in `BACKLOG.md` as the dataset gap to close before Phase 3.

### FVC2002 DB1_B–DB4_B (Phase 3 evaluation — fingerprint)

- **Composition used:** the four FVC2002 "B" sets, 80 images each = 10 fingers (ids 101–110) × 8 impressions (`<finger>_<impression>.tif`), 320 images / 40 fingers in all. Each set comes from a **different capture source**, so they are not interchangeable samples of one population (Maio et al. 2002; sensor list from the FVC2002 databases page, <http://bias.csr.unibo.it/fvc2002/databases.asp>, checked 2026-12-16):

  | Set | Capture source | Image size | Resolution | Zip (bytes) | Fetched |
  |---|---|---|---|---|---|
  | DB1_B | optical sensor (real fingers) | 388×374 | 500 dpi | 4,723,862 | 2026-12-14 |
  | DB2_B | optical sensor, different model (real fingers) | 296×560 | 569 dpi | 10,476,126 | 2026-12-16 |
  | DB3_B | capacitive sensor (real fingers) | 300×300 | 500 dpi | 5,824,725 | 2026-12-16 |
  | DB4_B | **synthetic** — generated by SFinGe v2.51, no real fingers | 288×384 | ≈500 dpi | 6,109,071 | 2026-12-16 |

  DB4_B is machine-generated, not captured from people. A score on it says how SourceAFIS handles SFinGe's synthetic ridges, not how it handles real users, so it must stay visibly separate from the real-sensor sets wherever numbers are reported. Within one set, all-vs-all gives 280 genuine and 2,880 impostor pairs — small; the numbers it produces are preliminary and say so in `docs/performance.md`. DB1_B was scored first and alone (all 80 encode with SourceAFIS 3.18.1).
- **Primary source:** FVC2002 download page, <http://bias.csr.unibo.it/fvc2002/download.asp> → `Downloads/DB1_B.zip` … `Downloads/DB4_B.zip` (sizes and fetch dates in the table above). Direct download for all four: no registration, form, login or licence click-through (rechecked 2026-12-16 for DB2_B–DB4_B). The FVC2000 and FVC2004 pages offer their own `DB*_B` sets the same way.
- **License / terms — exact wording, as checked 2026-12-14:** the download page carries **no licence text**. Its only terms-like wording is the footer "© 2001-2002 BioLab - University of Bologna" and the note that "The full FVC2000, FVC2002 and FVC2004 databases are available with the: Handbook of Fingerprint Recognition (Third Edition) D. Maltoni, D. Maio, A. K. Jain, J. Feng Springer, 2022." TANIK therefore treats the B sets as copyrighted research data offered for free download: used locally for evaluation only, **never redistributed** (not committed, not mirrored, not packaged), and credited. If BioLab publishes stricter terms, this entry and the evaluation follow them.
- **Citation:** D. Maio, D. Maltoni, R. Cappelli, J. L. Wayman, A. K. Jain, "FVC2002: Second Fingerprint Verification Competition", *Proc. 16th ICPR*, 2002, vol. 3, pp. 811–814.
- **Where it lives:** outside the repo, one folder per set: `notebooks/data/fvc2002/DB1_B/` … `DB4_B/` (gitignored). Scored in two runs of `tests/evaluation/run_evaluation.py --modality fingerprint --dataset fvc --jar-dir <jars>`: the three real-sensor sets pooled as one evaluation (`--path <fvc2002>/DB1_B <fvc2002>/DB2_B <fvc2002>/DB3_B --run-name fvc-real`, label "FVC2002 DB1_B–DB3_B") and the synthetic set alone (`--path <fvc2002>/DB4_B --run-name fvc-synthetic`). Both run inside the inference Docker image (the host has no Java 17); `--jar-dir` points at SourceAFIS's dependency jars fetched by `python -m tanik_inference.vendor.sourceafis_deps fetch <jars>` (the vendored jar is not self-contained). FVC2000, FVC2002 and FVC2004 each ship different `DB1_B`…`DB4_B` sets, so the run refuses to start unless the release is known — from an `fvc2002`-style folder in `--path` or from `--source-label` — and the performance table names it.
- **Pooling decision (2026-12-16):** DB1_B–DB3_B are pooled into one block so the real-sensor N is 30 fingers / 240 images (840 genuine pairs) instead of 10 / 80 / 280. Each finger stays its own identity per set (`DB2_B:101` ≠ `DB1_B:101`), so genuine pairs are always within one set; impostor pairs are all-vs-all and therefore include pairs across sets, i.e. across sensors. Those cross-sensor impostor pairs are likely easier to reject than same-sensor ones, so the summary counts them and `docs/performance.md` states how many there are. DB4_B is synthetic, so the harness **refuses** to pool it with real-sensor sets and it gets its own block, marked synthetic. Each set must be its own `--path`: the harness searches folders recursively, so it also refuses a `--path` that holds other `DB*_B` folders (e.g. `--path <fvc2002>`, or a `DB4_B` nested in `DB1_B`). Otherwise a synthetic set could get in without its name ever being checked. The pooled block supersedes the earlier DB1_B-only block (DB1_B is part of it); the old `results/fvc/` summary is removed before regenerating the doc.
- **Not used:** FVC A sets (the full databases) — they ship with the Springer handbook, not as a free download.

## Planned (access in progress) — PAD (Phase 4)

The Phase 4 PAD module needs labelled bona-fide-vs-attack pairs. Candidate sources, in order of preference (final selection happens in Phase 4 once licensing is verified):

### NDIris3D (University of Notre Dame)

- **Composition:** Live + 3D-printed iris attacks.
- **Access:** ND CVRL, same license route as ND-IRIS-0405. Follow the `docs/nd-iris-0405-access.md` procedure with the dataset name swapped.
- **Role:** Strong candidate for the v1 iris-PAD training/evaluation set.

### CASIA-Iris-Fake (Institute of Automation, Chinese Academy of Sciences)

- **Composition:** Live + printed-photo + contact-lens iris attacks.
- **Access:** Request-based via CASIA's biometrics group. Older but well-cited.

### LivDet-Iris and LivDet-Fingerprint (annual competitions)

- **Composition:** Per-edition bona-fide + spoof sets across multiple sensors and attack types. LivDet-Iris-2017 / 2020 / 2023; LivDet-Fingerprint similar cadence.
- **Access:** Per-edition; <https://livdet.org/>.
- **Role:** Useful as evaluation sets even if v1 trains on a different dataset — published per-year results give a realistic upper bound on what software-only PAD achieves.

See `docs/pad.md` for the full PAD plan, including ISO/IEC 30107 framing and the candidate approaches.
