# Changelog

All notable changes to TANIK go here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/). `v0.1.0` is the first tag: a snapshot taken mid-Phase 3 so people can try a pinned version. Development before it is in the git history.

---

## [Unreleased]

Nothing yet since `v0.1.0`.

---

## [0.1.0] — 2026-12-16

### What you get

- **A one-command local demo.** `make samples` downloads public iris images (Worldcoin `open-iris` demo set) and NIST MINEX III fingerprints into a gitignored `samples/` folder; `make demo` builds and starts the inference service and the client with Docker Compose, waits for `/api/v1/health` and prints the URLs and a `curl` example. `make down` stops it.
- **An offline CLI with no server and no database.** `python -m tanik_inference.cli match --modality iris|fingerprint A B` (installed as `tanik match`) runs the same engines on two files and prints MATCH / NO MATCH with the score. Exit 0 = match, 1 = no match, 2 = error. Fingerprint needs Java 17.
- **Enrol and verify for both modalities** over HTTP (`/api/v1/iris/*`, `/api/v1/fingerprint/*`) and in the Next.js client. Iris uses [`worldcoin/open-iris`](https://github.com/worldcoin/open-iris); fingerprint uses [SourceAFIS](https://sourceafis.machinezoo.com/) 3.18.1 through JPype. Only templates are stored, never raw images.
- **A fusion endpoint, `POST /api/v1/verify`, with placeholder calibration.** Weights and normalisation anchors are defaults, not measured; every response says `calibration_status: "placeholder"`.
- **An evaluation harness and its first numbers.** `tests/evaluation/run_evaluation.py` scores every pair of a dataset, reports FAR/FRR/EER with 95 % Clopper–Pearson intervals, and writes the measured block of [`docs/performance.md`](docs/performance.md). The first runs are on small public sets (MMU1 iris: 4 identities; FVC2002 DB1_B–DB3_B fingerprint: 30 fingers from three real sensors, pooled in one run, with the synthetic DB4_B reported as its own block). They show that the pipeline works; they do not measure real-world accuracy. The numbers, with sample sizes and intervals, live only in that document.

### Known limits in this release

- No liveness / presentation-attack detection. A printed iris photo of an enrolled subject will match (Phase 4).
- Fusion calibration is a placeholder (see above).
- The public fingerprint samples have one impression per finger, so the fingerprint demo with them can only show a correct non-match.
- No authentication, no template encryption at rest, no replay protection. See [`docs/threat-model.md`](docs/threat-model.md).
- The hosted demo (Render backend) is offline; run it locally.
