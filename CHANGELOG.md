# Changelog

All notable changes to TANIK go here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project adheres roughly to [Semantic Versioning](https://semver.org/) at the per-phase level — there is no formal release cadence yet, so the sections below are organised by **roadmap phase** rather than by version tag.

Before `v0.1.0` the sections were organised by roadmap phase. `v0.1.0` is the first tag: a snapshot taken mid-Phase 3 so people can try a pinned version, not a "Phase 5 done" release. From here on, changes collect under [Unreleased] and move into a version section when the owner tags one (steps in [`RELEASING.md`](RELEASING.md)).

---

## [Unreleased]

Nothing yet since `v0.1.0`.

---

## [0.1.0] — first tagged release (date set when the owner tags it)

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

### Added — first-minute experience (2026-12)

- **`tanik_inference/cli.py`** — offline `match` command for iris and fingerprint; unexpected engine errors exit 2 rather than looking like a non-match.
- **`scripts/fetch-samples.sh`** (`make samples`) — idempotent, time-boxed downloads; NIST raw `.gray` prints transcoded to PNG with the Python standard library.
- **`scripts/demo.sh`** (`make demo` / `make down`) — compose up with a bounded health wait.
- **`npm run test:live`** (client) — Playwright in installed Google Chrome against the real `make demo` stack: iris enrol → "Verify this subject" → verify by upload must match, with the camera denied and with a fake camera. Not in CI (needs Docker, samples, Chrome).

### Added — evaluation harness (2026-12)

- **`tests/evaluation/`** — pairing, FAR/FRR/EER and Clopper–Pearson intervals (`metrics.py`, `harness.py`), dataset adapters for MMU, the Worldcoin fixtures and FVC `DB*_B` (`adapters.py`), `run_evaluation.py` (CSV scores, JSON summary, template/score cache) and `--write-doc`, which regenerates the measured block of `docs/performance.md`. Service thresholds are deliberately left at their defaults: the sets are too small to move them.


### Fixed — fingerprint endpoints in Docker (2026-12-15)

- **SourceAFIS now starts with its runtime dependencies.** The vendored `sourceafis-3.18.1.jar` is the plain Maven artifact, not a fat jar, and `_ensure_jvm` put only it on the classpath, so every `/api/v1/fingerprint/*` call (and the fingerprint half of fusion) returned 500 with `NoClassDefFoundError: com.fasterxml.jackson.core.JsonFactory` in the Docker image. Local tests skip the JVM suite, so nothing caught it. Now:
  - `tanik_inference/vendor/sourceafis_deps.py` is the single pinned list (13 jars, SHA-1 each) with a bounded `fetch` (60 s timeout, 30 MB cap, written only after the checksum matches). The evaluation harness imports it instead of keeping its own copy.
  - `fingerprint_engine.jvm_classpath` builds the classpath from the SourceAFIS jar plus the deps in `TANIK_SOURCEAFIS_DEPS_DIR` (default `vendor/deps/`). A missing or corrupt jar raises an error naming it, before the JVM starts.
  - The inference Dockerfile fetches the deps in its builder stage (a checksum mismatch fails the build) and copies them world-readable into the runtime image. CI runs the same fetch before the tests.
  - Checked over HTTP against the compose image: fingerprint enrol 201; verify with the same finger 200 `matched: true`; verify with a different finger 200 `matched: false`.

### Changed — public tree cleanup before launch (2026-12-15)

- The employer briefing and the talk deck moved out of the public tree (into a gitignored `docs/private/`); the docs index, README tree and architecture tree no longer list them. Docs that addressed one specific company now address biometrics engineers in general.

### Fixed — iris upload blocked without a camera; verify link dead after enrol (2026-12-15)

- Blocking the camera prompt, or having no camera, left the iris Enroll/Verify button disabled even after uploading a file, because the camera error moved the page's capture store to FAILED (only in production builds; dev mode threw instead, so e2e missed it). Camera errors now stay inside the Camera tab, with a "No camera? Use Upload file" hint (`components/iris-form.tsx`).
- "Verify this subject" after an enrolment (iris and fingerprint) opened a verify page that could never submit: the mount effect read the render-time store snapshot (the enrol page's SUCCESS) and skipped `startCapture`. It now reads the live state.
- Tests: `tests/e2e/camera-unavailable.spec.ts` (3) and `tests/e2e/enroll-then-verify.spec.ts` (2), each shown failing with its fix reverted; checked by hand in Google Chrome against the Docker demo (camera blocked, no camera, granted). e2e 23/23.

### Fixed — fingerprint CLI hung after printing (2026-12-15)

- `python -m tanik_inference.cli match --modality fingerprint …` printed the right decision and then never exited. The JVM was started on an `asyncio.to_thread` worker, and JPype's exit hook (`DestroyJavaVM` from the main thread) then waits forever. The CLI now starts the JVM on the main thread first (`fingerprint_engine.start_jvm()`). New subprocess test with a timeout: it fails (times out) without the fix.
- README: the fingerprint CLI line also needs the SourceAFIS dependency jars (`python -m tanik_inference.vendor.sourceafis_deps fetch`), not only Java 17.

### Fixed — inference server skipped graceful shutdown after a fingerprint request (2026-12-15)

- Once a fingerprint request had started the JVM, its signal handlers took over: `docker compose down` (SIGTERM) or Ctrl-C killed the server at once (exit 143/130) instead of letting uvicorn finish in-flight requests. The JVM now starts with `-Xrs`, so signals stay with Python (`fingerprint_engine._ensure_jvm`).
- The suspected server exit hang (BACKLOG, same root as the CLI hang above) was checked and does not happen in the server; evidence is in BACKLOG, item closed.
- Test: `tests/test_server_shutdown.py` (SIGTERM and SIGINT against a real uvicorn process, 15 s exit deadline); both cases fail with `-Xrs` removed.

### Fixed — client first impression (2026-12-15)

- The UI rendered in the browser's serif fallback: `globals.css` defined `--font-sans: var(--font-sans)` (a self-reference, so invalid). It now points at the Geist variable `--font-geist-sans`.
- Browser tab title was the scaffold's "Create Next App"; now names TANIK.
- Home-page cards inherited the button's `whitespace-nowrap`, so their descriptions overflowed once the real font loaded. They wrap now.
- README screenshots in `docs/img/`, captured from the real local stack by `scripts/readme-screenshots.mjs`.

### Added — Phase 1 deploy (shipped 2026-04-26)

- **Public deployment**: Vercel (client) + Render (backend) ([e63678d](https://github.com/Ayberkone/tanik/commit/e63678d), [c9e599a](https://github.com/Ayberkone/tanik/commit/c9e599a), task #32). Live at <https://tanik.vercel.app> and <https://tanik.onrender.com>. Free-tier trade-offs known and documented (Render 15-minute sleep, ephemeral SQLite on the free instance).
- **`next.config.ts` `output` gated on `BUILD_STANDALONE` env var** ([e63678d](https://github.com/Ayberkone/tanik/commit/e63678d)). Vercel's serverless runtime cannot route a self-hosted Next.js standalone bundle (every route 404s); Docker keeps `output: "standalone"` for the multi-stage runner image, Vercel leaves the variable unset and gets the default Vercel-routable build. Don't undo this without checking both deployment targets.

### Fixed — Phase 1 deploy DoD-walkthrough bugs (shipped 2026-04-27)

- **Camera no longer resets on every keystroke** ([b6a3009](https://github.com/Ayberkone/tanik/commit/b6a3009)). `WebcamCapture` had `onError` (and parents passed inline arrow `onCapture`) on its `useEffect` deps; React identity churn re-mounted the camera stream on every parent render. Fixed via the canonical "callback prop in a ref" pattern in both `WebcamCapture` and `IrisForm`. Comment in `WebcamCapture` documents why a single `react-hooks/set-state-in-effect` disable is load-bearing for the SSR-safe capability check.
- **Per-operation fetch timeouts replace the 25 s blanket default** ([b6a3009](https://github.com/Ayberkone/tanik/commit/b6a3009), supersedes [b6f1e10](https://github.com/Ayberkone/tanik/commit/b6f1e10)). Render free-tier cold-start (~30 s) plus iris pipeline (~3-5 s) was busting the original 25 s default and surfacing a meaningless `signal is aborted without reason` AbortError. New shape: 15 s for `/health`, 60 s for pipeline operations; AbortError messages now explain the cold-start cause so the user has a chance of self-diagnosing.

### Added — Phase 3 (in progress)

- **Unified `POST /api/v1/verify` endpoint** ([1220239](https://github.com/Ayberkone/tanik/commit/1220239), task #41). Accepts iris and/or fingerprint in a single multipart upload; returns one fused decision plus a per-modality breakdown. Backed by:
  - `tanik_inference/fusion.py` — pure normalisation + weighted-sum fusion. Piecewise-linear normalisation anchored at each modality's per-modality threshold (engine-native threshold maps to normalised `0.5`).
  - Configurable knobs via env (`TANIK_FUSION_*`, `TANIK_IRIS_HD_*`, `TANIK_FINGERPRINT_SCORE_CEIL`).
  - In-band `calibration_status: "placeholder"` honesty signal until task #43 ships measured weights.
- **`docs/fusion.md`** — methodology, the choice between min-max / z-score / piecewise-linear, the renormalisation scheme over present modalities, the placeholder caveat, and references (Ross & Jain 2003 score-level fusion taxonomy).
- **`docs/architecture.md`** — top-to-bottom system walkthrough; doubles as presentation material for biometrics engineers.
- **`docs/nd-iris-0405-access.md`** — step-by-step license-execution checklist for the Phase 3 iris dataset (task #11).
- **`CHANGELOG.md`** (this file) — backfilled from git history.
- 18 new unit tests in `tests/test_fusion.py` (anchor points, monotonicity, clamping, fusion identities) + 9 integration tests in `tests/test_unified_verify.py` (iris-only, fingerprint-only, both, impostor pair, half-supplied request, cross-modality `subject_id` 404, calibration-status surfacing). Backend: 39 + 22 tests pass on CI.

### Added — Phase 3 dataset prep

- **`docs/performance.md`** (skeleton) — locks the structure of the FAR/FRR/ROC report ahead of `#11` (ND-IRIS-0405) + the FVC-style fingerprint dataset landing. Every numeric cell is `TBD`; the harness in `tests/evaluation/` (`#43`) writes them when the data is available. Includes the explicit honesty pledge that no number in the document has ever been hand-typed.
- Outreach: `docs/outreach/nd-iris-request.md` repo URL placeholder filled in (repo is now public).

### Added — Phase 4 prep documentation (Phase 3 in-flight)

- **`docs/threat-model.md`** (working draft) — scope, attacker model, asset inventory, attack surface, and a concrete attack-by-attack table with current mitigations and gaps. Honest about what TANIK defends and what it doesn't (presentation attack, replay, template theft, template inversion, DoS, side-channels, image-decoder vulnerabilities). Maps gaps to specific Phase 4 work and to ISO/IEC 19795 / 24745 / 30107.
- **`docs/privacy.md`** (working draft) — KVKK + GDPR + EU AI Act posture. Per-data-category inventory of what's stored, where, and for how long. Calls out that templates *are* personal data ("zero-knowledge" is the wrong phrase); enumerates the gaps (consent UI, retention period, subject access portal, encryption at rest) and where they get closed.
- **`docs/pad.md`** (skeleton) — Phase 4 presentation-attack-detection plan. ISO/IEC 30107 framework (APCER/BPCER), candidate datasets (NDIris3D, CASIA-Iris-Fake, LivDet-Iris/Fingerprint), candidate approaches (heuristics → small CNN → vision foundation model). Honest about what software-only PAD cannot defend against (NIR replay, patterned contact lenses, high-quality silicone spoofs). API surface for `PAD_FAILURE` is now spec'd ahead of implementation.
- **`docs/admin-api.md`** (skeleton) — Phase 4 operator-facing API. Six endpoints under `/api/v1/admin/*` (health, subjects list/detail/delete, verifications, metrics, configuration). OIDC against deploying-org IdP; one role (`operator`); restart-required for configuration mutations by design. Audit log written for every mutating action with operator identity + reason. Honest gap list at the bottom (template export, bulk operations, webhooks — all left to Phase 4 implementation pass).
- **`docs/admin-dashboard.md`** (skeleton) — Phase 4 operator-facing UI. Five pages (overview, subjects, verifications, configuration, audit log) inside the same Next.js app at `/admin/*`. Read-mostly; deletion is the only mutation. Calibration callout when `placeholder` is the active fusion status. Same Next.js app rather than a separate one (cheaper share of theme + components; easy to split later if needed).

### Added — Phase 5 prep

- **`docs/blog-post-draft.md`** — full-length tech-blog draft reshaping `docs/architecture.md` for a non-academic biometric-engineer audience. Conversational tone, code snippets, "the interesting twist" framing on the calibration_status placeholder signal. Three suggested titles; "what I'd love feedback on" section ending with three concrete questions for biometric-industry readers. Publishable when the author is ready (with or without measured numbers).
- **Talk deck** — Marp-compatible 20-slide deck for a 15-20 minute technical talk to biometric-industry engineers, alongside the long-form `architecture.md` and the article-form `blog-post-draft.md`. (Moved out of the public tree before v0.1.0; see the 0.1.0 "Changed" note.)
- **`docs/glossary.md`** — biometrics vocabulary reference (modalities, iris-specific terms, fingerprint-specific terms, performance metrics, architecture concepts, standards bodies, privacy regulation, TANIK-specific honesty discipline). Doubles as a conversation anchor with industry engineers.
- **`docs/comparison.md`** — honest positioning of TANIK against (a) commercial vendors (Suprema, IDEMIA, NEC), (b) other open-source iris (CVRL OpenSourceIrisRecognition / TripletIris + ArcIris), (c) other open-source fingerprint (NIST NBIS, OpenBR, MCC research code), (d) face-recognition-only systems (and why TANIK doesn't compete there). Sets up the post-Phase-3 comparative study against TripletIris + ArcIris as the project's most valuable single publishable artefact.

### Added — Owner-side checklist

- **`OWNER-ACTIONS.md`** (root-level) — consolidates the tasks Claude cannot do (institutional license signatures, account creation, real-face DoD walkthrough, dataset acquisition) into one checklist with "smallest next step" framing. Five pending items; empty Done section ready to grow.

### Changed — Phase 3 iris-dataset plan revised again (PolyU primary)

User found the IEEE Biometrics Council resources page <https://ieee-biometrics.org/resources/biometric-databases/ocular-iris-periocular/> while CASIA's site was unreachable. The page surfaces the **PolyU Cross-Spectral Iris Database** hosted by Ajay Kumar at Hong Kong PolyU — web-form application, no institutional gate, **NIR + visible (paired)**, 12,540 images from 209 subjects. Strictly better fit for an unaffiliated solo author than ND-IRIS-0405 or CASIA, and the bi-spectral nature opens follow-up cross-spectral evaluation paths.

New files:
- `docs/polyu-iris-access.md` — primary access guide; comparison table of all five candidate iris datasets surfaced through this exploration; license terms (no commercial use; no redistribution; cite Ramaiah & Kumar 2017) documented and verified compatible with TANIK's MIT-licensed open-source posture.
- `docs/outreach/polyu-iris-request.md` — exact form-field text to paste into the PolyU web form. Independent-researcher affiliation stated honestly; intended-use paragraph specifically lists FAR/FRR/EER plus the optional cross-spectral follow-up; redistribution and citation handling explicit.

`OWNER-ACTIONS.md` item 1 rewritten as a four-tier plan: PolyU primary, ND-CVRL honest-ask parallel (already sent by user), CASIA when reachable, IIT Delhi / UBIRIS as further fallbacks. Previous CASIA-primary framing was correct given the information available at the time but is now superseded by the PolyU discovery.

### Changed — Phase 3 iris-dataset plan revised (CASIA primary, superseded)

User-feedback driven: the original `#11` framing assumed the ND-IRIS-0405 license could be navigated. Reading the license carefully showed a hard institutional-signature wall (no students, no postdocs, no non-delegated faculty, no Gmail submissions) — as a solo independent author this is a wall, not a friction point.

New plan (later superseded by PolyU discovery — see entry above):

- **Primary: CASIA-Iris-V4.** Application-based but individuals are eligible in practice. New `docs/casia-iris-access.md` (the access guide) and `docs/outreach/casia-iris-request.md` (a ready-to-adapt application email).
- **Parallel honest-ask: ND-CVRL.** New `docs/outreach/nd-iris-independent-author.md` puts the question to `[email removed]` plainly — does ND-CVRL have any path for unaffiliated open-source authors, or is the institutional wall hard? Ask once cleanly; the answer (likely "no") informs whether to chase institutional sponsorship or stay on CASIA.
- **No-gate fallback: UBIRIS.v2.** If both CASIA and ND-CVRL refuse, UBIRIS registration is open. Visible-light captures rather than NIR — documented trade-off.

`OWNER-ACTIONS.md` rewritten under item 1 to reflect the three-way ask. `docs/nd-iris-0405-access.md` opens with a status note flagging the institutional wall and pointing readers at the CASIA primary path.

### Changed — audit-driven consistency pass

- **Health endpoint extended.** `GET /api/v1/health` now returns `fingerprint_engine` (e.g. `"sourceafis/3.18.1"`) and `calibration_status` (`"placeholder"` today) alongside the existing `iris_engine` + `version`. JVM startup is *not* triggered by `/health` — the version string comes from a module constant. Contract + client `Health` type updated to match. A monitoring system polling `/health` can now flag deployments still on placeholder calibration without parsing the unified-verify response.
- **Home page surfaces calibration-placeholder.** The status pill now shows both engine versions and renders an amber "fusion calibration: placeholder" line when the backend reports `placeholder`. The honest in-band signal is now visible at the kiosk's top-level surface, not buried in the API response.
- **`docs/architecture.md` file-map sync.** Several Phase 4 prep docs were marked as "arrives in Phase 4" but had already shipped this session. Tree updated and reordered to match `docs/README.md`'s grouping.
- **`README.md` threat-model wording.** Said "the full threat model document arrives in Phase 4" — corrected to reflect that the working draft now exists and will be revised through Phase 4.

### Notes

- `#42` (threshold-slider UI) and `#43` (FAR/FRR/ROC harness) remain blocked on dataset acquisition (`#11`). Until then, `calibration_status` in unified-verify responses stays `"placeholder"`.
- Phase 4 prep docs are written ahead of Phase 4 implementation deliberately, to give presentation material immediately and to lock the framework in. They are explicitly marked as drafts/skeletons; the implementation pass in Phase 4 will revise them against the chosen PAD model and admin surface.

---

## Phase 2 — Fingerprint modality (shipped 2026-04-25, CI-verified 2026-04-25 → 2026-04-26)

### Added

- **SourceAFIS via JPype** ([dd99336](https://github.com/Ayberkone/tanik/commit/dd99336), task #34). In-process JVM, vendored `sourceafis-3.18.1.jar`, threadpool-offloaded `encode` + `match`. Mirrors `iris_engine`'s shape so adding fingerprint to the rest of the stack is a clean swap.
- **`BiometricEngine` Protocol** ([4079756](https://github.com/Ayberkone/tanik/commit/4079756), task #36). `runtime_checkable` contract with `name`, `template_version()`, `encode()`, `match()`. Storage refactored to be modality-agnostic — `subjects` table now carries `(modality, template_bytes, metadata_json)` instead of iris-shaped fields.
- **NIST MINEX III as fingerprint test fixture** ([ec4eddf](https://github.com/Ayberkone/tanik/commit/ec4eddf), `docs/datasets.md`, task #5). U.S. public domain validation imagery; six images across two subjects; downloaded into the gitignored fixture cache and transcoded raw `.gray` → PNG in `conftest.py`.
- **FingerprintEngine + discrimination tests** ([2311b88](https://github.com/Ayberkone/tanik/commit/2311b88), task #37). Self-match scores well above SourceAFIS's documented 40 (FMR=0.01%); three parametrised cross-subject pairs all score below it.
- **`/api/v1/fingerprint/{enroll,verify}` endpoints** ([2600d4a](https://github.com/Ayberkone/tanik/commit/2600d4a), task #38). Separate `FingerprintEnrollResponse` / `FingerprintVerifyResponse` schemas, `finger_position` enum, env-driven threshold (default `40.0`), cross-modality lookup → `404 SUBJECT_NOT_FOUND`, contract documented in `docs/api-contract.md`. Seven new endpoint tests.
- **Client UI for fingerprint** ([10d9b92](https://github.com/Ayberkone/tanik/commit/10d9b92), task #9). Separate `/fingerprint/{enroll,verify}` pages (upload-only — webcam capture not feasible for fingerprints). Home page restructured to a 4-card grid. `EnrollResult` / `VerifyResult` are now discriminated unions; pages narrow by modality. Five new Playwright tests; existing 10 still green.

### Fixed / Changed

- **Backend CI surfaces pytest failures publicly** ([960e8a0](https://github.com/Ayberkone/tanik/commit/960e8a0)). Promotes pytest failures to `::error::` workflow annotations readable via the public `check-runs/{id}/annotations` endpoint without GitHub auth — useful when the user is away and Claude needs to debug remotely.
- **JPype `convertStrings=False` flag dropped.** It worked locally but caused the first CI failure; let JPype's default win. Bytes inputs to `JArray(JByte)` are now wrapped in explicit `bytes(...)` to remove memoryview/bytearray ambiguity at the FFI boundary.

### Notes

- Phase 2 was started with Phase 1 `#32` (deploy) + `#33` (DoD walkthrough) still open — a deliberate exception the author signed off on (deploy paused on author's decision, not a technical blocker). Phase 2 itself is closed against ROADMAP's stated DoD modulo the FVC same-finger-pair gap (BACKLOG entry).

---

## Phase 1 — Iris backend + minimal client (implementation shipped 2026-04-25; deployed 2026-04-26)

### Added

- **FastAPI inference service** with `/health`, `/api/v1/iris/{enroll,verify}` ([7287213](https://github.com/Ayberkone/tanik/commit/7287213), [3cba2c6](https://github.com/Ayberkone/tanik/commit/3cba2c6)). Pydantic-strict request models, magic-byte upload validation, threadpool-offloaded iris pipeline, structured request logging.
- **Next.js 16 client** ([7efb221](https://github.com/Ayberkone/tanik/commit/7efb221), [11d596b](https://github.com/Ayberkone/tanik/commit/11d596b), [d7c8df1](https://github.com/Ayberkone/tanik/commit/d7c8df1)). App Router, React 19, TypeScript strict, Tailwind 4, shadcn/ui (`base-nova`), Zustand 5. Capture state machine with explicit transitions; webcam component with strict `getUserMedia` cleanup; enroll + verify pages.
- **End-to-end test suites + GitHub Actions CI** ([b7e9ed0](https://github.com/Ayberkone/tanik/commit/b7e9ed0), [c4208f4](https://github.com/Ayberkone/tanik/commit/c4208f4), [760a8a4](https://github.com/Ayberkone/tanik/commit/760a8a4)). Backend pytest with in-memory SQLite + Worldcoin public iris fixtures; Playwright e2e for the client with browser-real webcam tests.
- **Multi-stage Dockerfiles + Docker Compose orchestration** ([f4d5b3a](https://github.com/Ayberkone/tanik/commit/f4d5b3a), [f37f238](https://github.com/Ayberkone/tanik/commit/f37f238)). Internal bridge network, named volume for SQLite, healthchecks on both services, `docs/development.md` covering native + hybrid + Compose flows.
- **Documentation lock-in** ([3fee024](https://github.com/Ayberkone/tanik/commit/3fee024), [f37f238](https://github.com/Ayberkone/tanik/commit/f37f238)). `docs/api-contract.md` (source of truth for the HTTP API); `docs/sequence-flow.md` (Mermaid state machine + sequence diagrams); `docs/development.md`.
- **Outreach captured** ([75713ce](https://github.com/Ayberkone/tanik/commit/75713ce)). Adam Czajka (ND CVRL) confirmed the ND-IRIS-0405 access path and pointed at <https://github.com/CVRL/OpenSourceIrisRecognition> (TripletIris + ArcIris — both NIST IREX X-leaderboarded). Filed in `BACKLOG.md` as a Phase 3.5 / Phase 5 follow-up.

### Fixed

- **Structured (logfmt) logging across endpoints** ([b104054](https://github.com/Ayberkone/tanik/commit/b104054)).
- **CI hardening**: `setup-uv` pinned to `v8.1.0` (no moving `v8` tag exists), legitimate React 19 lint warnings suppressed, `sqlite:///:memory:` env value correctly quoted in YAML ([dbdf1bc](https://github.com/Ayberkone/tanik/commit/dbdf1bc), [da1445b](https://github.com/Ayberkone/tanik/commit/da1445b), [0465f20](https://github.com/Ayberkone/tanik/commit/0465f20)).

### Pending

- `#33` Phase 1 DoD verification — pivoted to **local-first dev** at the end of the 2026-04-27 session after the deployed cold-start surfaced two real bugs (now fixed in `b6a3009`). Walkthrough resumes against `localhost:3000` + `localhost:8000`; `#33` closes once the iris flow runs end-to-end with the author's actual face.

(`#32` deployed; see the "Phase 1 deploy" entries under Unreleased.)

---

## Phase 0 — Iris pipeline spike (shipped 2026-04-22)

### Added

- **`notebooks/00_iris_spike.ipynb`** ([cbee934](https://github.com/Ayberkone/tanik/commit/cbee934)) — runs the full Worldcoin `open-iris` pipeline on a sample iris image, visualises each intermediate stage (segmentation mask, normalised iris, iris code), and computes Hamming distances for same-eye and different-eye pairs. Same-eye distances are visibly lower than different-eye distances on the sampled pairs.
- **Project scaffolding** — `README.md`, `LICENSE` (MIT), `ROADMAP.md`, `BACKLOG.md`, `CLAUDE.md`, repo directory layout ([b4940d1](https://github.com/Ayberkone/tanik/commit/b4940d1) → [75a135d](https://github.com/Ayberkone/tanik/commit/75a135d)).

---

## Engineering tooling (separate from the application changelog)

- **`/handoff` + `/load` slash commands** ([5dfec09](https://github.com/Ayberkone/tanik/commit/5dfec09), [aebb4ca](https://github.com/Ayberkone/tanik/commit/aebb4ca), [907c7ef](https://github.com/Ayberkone/tanik/commit/907c7ef)) — clean session boundaries for Claude Code; renamed from `/resume` after collision with the built-in command. Lives in `.claude/skills/`.
- **Engineering tooling ported from the author's other projects** ([c38af59](https://github.com/Ayberkone/tanik/commit/c38af59)) — agents, skills, hooks, commands.
