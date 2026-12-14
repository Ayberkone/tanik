# Contributing to TANIK

Thanks for looking. TANIK is a small reference system for iris + fingerprint authentication, maintained by one person on evenings and weekends. Issues, "I ran it" reports and focused pull requests are all welcome. Expect replies within a few days, not hours.

Before a non-trivial change, please read [`README.md`](README.md) and [`ROADMAP.md`](ROADMAP.md). The roadmap is phased, and work from a later phase is usually deferred to [`BACKLOG.md`](BACKLOG.md) rather than merged early. If you are unsure whether something fits, open an issue first.

## Run it

The quickest path is Docker (needs Docker, curl and python3):

```bash
make samples   # public sample images -> ./samples (gitignored)
make demo      # build + start both services, wait for health, print URLs
make down
```

Native backend, native client and hybrid setups are in [`docs/development.md`](docs/development.md).

## Tests

Backend (Python 3.10; `open-iris` pins it):

```bash
PYTHONPATH=apps/inference .venv/bin/python -m tanik_inference.vendor.sourceafis_deps fetch   # once, for the fingerprint tests
.venv/bin/pytest apps/inference/tests
```

The fingerprint tests need Java 17 and skip cleanly without it. CI (`.github/workflows/backend.yml`) runs them against Temurin 17.

Client:

```bash
cd apps/client && npm ci
npm run lint && npm run build && npm run test:e2e
```

A pull request should keep both suites green and add a test for new behaviour.

## Code conventions (short version)

- Backend: FastAPI + Pydantic **v1** API (pinned by `open-iris`), `opencv-python-headless`, CPU-bound biometric work offloaded to a thread pool, `logging` not `print`.
- Uploads are checked by magic bytes, not the `Content-Type` header.
- **Raw biometric images never touch disk.** Only extracted templates are stored.
- Thresholds, weights, URLs and CORS origins come from environment variables.
- Client: TypeScript strict; the capture flow is an explicit state machine; every webcam `MediaStreamTrack` is stopped in effect cleanup.
- If you change the API, update [`docs/api-contract.md`](docs/api-contract.md) in the same PR. If a change invalidates a doc claim, fix the doc in the same PR.
- No analytics, tracking or telemetry. Ever. This is a biometric system.

## Honesty rules for contributions

These matter more than any style rule. A PR that breaks one will be asked to change, however good the code is.

- **No invented accuracy numbers.** FAR / FRR / EER and latency figures come only from the harness in `tests/evaluation/` (`run_evaluation.py --write-doc`), which writes [`docs/performance.md`](docs/performance.md). Don't type numbers into the README, docs or API responses by hand. "TBD" is fine.
- **Quote numbers with their context.** Dataset, sample size and confidence interval travel with every figure. Small public sets don't support real-world claims.
- **No overclaiming.** No "production-ready", "military grade", "state of the art", "unspoofable". There is no liveness / presentation-attack detection yet. Say so when it matters.
- **Precise privacy language.** Templates are stored and are personal data under GDPR / KVKK. "Zero-knowledge" and "irreversible" are wrong words here.
- **Credit what you build on.** Iris recognition is Worldcoin's [`open-iris`](https://github.com/worldcoin/open-iris); fingerprint matching is [SourceAFIS](https://sourceafis.machinezoo.com/). Cite the paper when you borrow a method (score normalisation, fusion, PAD).
- **No private biometric data in the repo.** Datasets are downloaded into gitignored folders under their own licences; see [`docs/datasets.md`](docs/datasets.md).

## Out of scope (please ask first)

Face recognition as a third modality, a mobile app, and new ML dependencies beyond `open-iris` and SourceAFIS are deliberately out of scope for now.

## Security issues

Please don't open a public issue for a vulnerability. See [`SECURITY.md`](SECURITY.md).

## Licence

By contributing you agree that your contribution is licensed under the [MIT License](LICENSE).
