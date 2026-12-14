# tanik-inference

FastAPI service that runs the iris (and later, fingerprint) biometric pipeline. Source of truth for the API contract is `../../docs/api-contract.md` — implementation must agree with it.

## Local dev

Uses the repo-root `.venv` (Python 3.10, with `open-iris` already installed via `IRIS_ENV=SERVER`). See `../../notebooks/README.md` for the venv setup if you have not done it yet.

```bash
# from repo root
uv pip install --python .venv/bin/python -e "apps/inference[dev]"

# run the service
.venv/bin/uvicorn tanik_inference.main:app --reload --port 8000

# health check
curl http://localhost:8000/api/v1/health
# -> {"status":"ok","iris_engine":"open-iris/1.11.1","version":"0.1.0"}

# OpenAPI / Swagger
open http://localhost:8000/docs
```

## Offline match CLI (no server, no DB)

Compares two image files with the same engines, validation and thresholds as
the API (image A as if enrolled, image B as if presented at verify). Images stay
in memory; nothing is enrolled or written.

```bash
# from apps/inference/
python -m tanik_inference.cli match --modality iris A.png B.png
python -m tanik_inference.cli match --modality fingerprint A.png B.png --json   # needs Java 17 + JPype1
```

Exit code: `0` match, `1` no match, `2` error. `--threshold` overrides the
configured one for a single run; `--eye-side` applies to iris. Installed as a
package (`pip install -e apps/inference`), the same command is `tanik match ...`.
Thresholds are the configured defaults below, not values calibrated on TANIK's own data.

## Configuration

Environment variables (all optional, prefixed `TANIK_`):

| var | default | meaning |
|---|---|---|
| `TANIK_LOG_LEVEL` | `INFO` | stdlib log level |
| `TANIK_CORS_ALLOW_ORIGINS` | `http://localhost:3000` | comma-separated allowlist; no wildcards |
| `TANIK_DB_URL` | `sqlite:///./tanik.db` | SQLAlchemy URL; SQLite for v1 |
| `TANIK_IRIS_MATCH_THRESHOLD` | `0.37` | Hamming distance below which iris verify returns `matched: true` |
| `TANIK_MAX_UPLOAD_BYTES` | `10485760` | reject uploads larger than this with 413 |
| `TANIK_SOURCEAFIS_DEPS_DIR` | `tanik_inference/vendor/deps` | folder with SourceAFIS's pinned runtime-dependency jars (fill it with `python -m tanik_inference.vendor.sourceafis_deps fetch`); the fingerprint engine refuses to start the JVM, naming the missing jars, if any is absent or fails its SHA-1 |

## Fingerprint engine (SourceAFIS)

Fingerprint matching uses [SourceAFIS](https://sourceafis.machinezoo.com/) 3.18.1 through JPype, in an in-process JVM started on the first fingerprint request (Java 11+ required). Only the plain Maven `tanik_inference/vendor/sourceafis-3.18.1.jar` is committed; its 13 runtime dependencies (Jackson, fastutil, commons-io, …) are pinned with SHA-1s in `tanik_inference/vendor/sourceafis_deps.py` and fetched from Maven Central, never committed:

```bash
# native dev: fill tanik_inference/vendor/deps/ (gitignored); each jar is SHA-1-checked
PYTHONPATH=apps/inference .venv/bin/python -m tanik_inference.vendor.sourceafis_deps fetch
```

The Docker image runs the same fetch in its builder stage (a checksum mismatch fails the build) and sets `TANIK_SOURCEAFIS_DEPS_DIR=/opt/sourceafis-deps`. If a jar is missing or corrupt, the first fingerprint request fails with an error naming the missing jars instead of a `NoClassDefFoundError`.

## Tests

```bash
.venv/bin/pytest apps/inference/tests
```

## Docker

Multi-stage build at `apps/inference/Dockerfile`. Runs as a non-root `tanik` user; SQLite DB lives at `/data/tanik.db` so an operator can mount a volume to persist enrolled templates across restarts. The ONNX iris segmentation model is pre-downloaded during the builder stage to keep cold-start fast.

```bash
# build (run from repo root so the build context contains apps/inference/)
docker build -f apps/inference/Dockerfile -t tanik-inference:dev .

# run with a persistent DB volume + the default port
docker run --rm -p 8000:8000 -v tanik-data:/data tanik-inference:dev

# health check
curl http://localhost:8000/api/v1/health
```

Fingerprint enrol + verify against the running image (checked 2026-12-15 with NIST MINEX III validation images, see `apps/inference/tests/conftest.py`; PNG files):

```bash
curl -F image=@right_index.png http://localhost:8000/api/v1/fingerprint/enroll          # 201, returns subject_id
curl -F image=@right_index.png -F subject_id=<id> http://localhost:8000/api/v1/fingerprint/verify   # 200, matched: true
```

The `docker-compose.yml` at the repo root wires this image alongside the Next.js client on an internal bridge network.
