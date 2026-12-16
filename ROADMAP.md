# TANIK Roadmap

This document defines **what "done" means** for each phase of the project. Phases ship before the next one starts. If something feels like it belongs to a later phase, it goes in `BACKLOG.md` — it does not get silently absorbed into the current phase.

This is a discipline document as much as a planning document. The failure mode for this project is not running out of ideas; it is scope creep killing momentum before anything ships.

---

## Phase 0 — Spike

**Goal:** Prove the iris pipeline runs on my machine and I understand what it does.

**Scope:** A single Jupyter notebook.

**Deliverables:**
- `notebooks/00_iris_spike.ipynb` — loads a sample iris image, runs the full Worldcoin `open-iris` pipeline, visualizes each intermediate stage (segmentation mask, normalized iris, iris code), and computes Hamming distances for same-eye and different-eye pairs.
- `notebooks/README.md` — how to obtain a sample iris dataset legally, how to run the notebook.

**Definition of done:**
- Notebook runs top-to-bottom with no manual intervention on a fresh conda env.
- Same-eye Hamming distances are visibly lower than different-eye distances on a minimum of 10 sample pairs.
- I can explain what an iris code is, what Hamming distance means in this context, and why the distribution of same-eye vs different-eye distances matters — in my own words, without looking it up.

**Out of scope:** Any web stack, any backend, any fingerprint work, any UI.

**Estimated effort:** 1 weekend.

---

## Phase 1 — Iris backend + minimal client

**Goal:** End-to-end iris enrollment and verification through a real web stack, deployed somewhere public.

**Scope:**
- FastAPI inference node with `POST /api/v1/iris/enroll` and `POST /api/v1/iris/verify`.
- Next.js client with two flows: Enroll (capture or upload, name the user) and Verify (capture or upload, see match score).
- SQLite storage for enrolled iris templates. No raw image persistence.
- Pydantic-strict request validation; `run_in_threadpool` for the ML work; `opencv-python-headless` in requirements.
- Zustand state machine with explicit states (`IDLE | CAPTURING | UPLOADING | PROCESSING | SUCCESS | FAILED`).
- Multi-stage Dockerfiles for both services; `docker-compose.yml` with an internal bridge network.
- `docs/sequence-flow.md` (Mermaid) — first version, iris-only.
- `docs/api-contract.md` — first version, iris-only.
- `docs/development.md` — first version.

**Definition of done:**
- `docker compose up --build` starts both services with no manual steps.
- A user can enroll via the UI and then verify against their enrollment, seeing a match score, in under 10 seconds end-to-end.
- A different person's iris image verified against the first user's enrollment produces a clearly non-matching score.
- CI runs the backend unit tests on every push (GitHub Actions).
- README and the three docs above are committed and accurate.
- Deployed to a reachable URL (Railway, Fly, or a cheap VPS).

**Out of scope:** Fingerprint, fusion, liveness, admin dashboard, threshold tuning UI, ROC curves.

**Estimated effort:** 2-3 weekends at ~20 hrs/week.

---

## Phase 2 — Fingerprint modality

**Goal:** Add fingerprint as a second modality, sharing the architectural spine.

**Scope:**
- SourceAFIS integration in the inference node.
- `POST /api/v1/fingerprint/enroll` and `POST /api/v1/fingerprint/verify`.
- A shared `BiometricEngine` interface in the Python code so iris and fingerprint expose the same contract from the service's perspective.
- Client UI extended with a fingerprint upload/capture flow.
- Public fingerprint dataset sourced and documented in `docs/datasets.md`.
- `docs/api-contract.md` extended with fingerprint endpoints.

**Definition of done:**
- Fingerprint enrollment and verification work independently of iris, through the UI.
- Same-finger vs different-finger pairs produce correctly separated scores on a sample from the chosen public dataset.
- The `BiometricEngine` interface is used by both modalities; adding a third (theoretically) would not require touching the API layer.

**Out of scope:** Fusion. The two modalities work independently at this phase; combining them is Phase 3.

**Estimated effort:** 2-3 weekends.

---

## Phase 3 — Fusion, thresholds, honest metrics

**Goal:** Move from "two working modalities" to "one fused decision, with real numbers."

**Scope:**
- A unified `POST /api/v1/verify` endpoint that accepts both modalities and returns a fused decision.
- Score normalization: Hamming distance → [0,1], SourceAFIS similarity → [0,1]. Documented in `docs/fusion.md`.
- Weighted-sum fusion with weights tuned on a held-out calibration set, not guessed. The calibration methodology and the resulting weights go in `docs/fusion.md`.
- `tests/evaluation/` scripts that compute FAR, FRR, and an ROC curve on a held-out test set. Output to `docs/performance.md`.
- Client UI: threshold slider that re-runs the decision live, showing how FAR and FRR move together.

**Definition of done:**
- `docs/performance.md` contains measured FAR and FRR for iris alone, fingerprint alone, and fused — with the test set size and composition documented.
- An ROC curve image is checked into the repo and referenced from the README.
- The threshold slider in the UI, when moved, visibly trades off false accepts vs false rejects in real time on the test set.
- No hand-written magic numbers anywhere in the repo — every threshold and weight has a source in `docs/fusion.md` or `docs/performance.md`.

**Out of scope:** Liveness, admin dashboard.

**Estimated effort:** 2 weekends.

---

## Phase 4 — Liveness (presentation attack detection) + admin

**Goal:** Add the gate that separates toy demos from real biometric systems, and the operator surface that a real kiosk would need.

**Scope:**
- A PAD module that runs before the biometric pipeline. For v1, honestly scope what this is: a basic printed-photo / replay-video detector trained on a public PAD dataset, or an integration with an existing PAD model. The limitations go in `docs/pad.md` in plain language — no overclaiming.
- Failsafe rule: if the PAD score is below a documented threshold, the biometric pipeline does not run, and the API returns a structured rejection with `error_code: "PAD_FAILURE"`.
- Admin dashboard: enrollment count, recent verification attempts with timestamps and outcomes, aggregate quality and liveness scores.
- `docs/pad.md` — what v1 detects, what it doesn't, what real iris-PAD and fingerprint-PAD would require.
- `docs/threat-model.md` — first complete version, including the replay-attack roadmap.
- `docs/privacy.md` — KVKK/GDPR handling, template-vs-image distinction, retention, access logging.

**Definition of done:**
- A printed photo of an enrolled user's iris is rejected at the PAD gate, not at the biometric gate.
- The admin dashboard shows at least: total enrollments, total verification attempts, success rate, median liveness score, median quality score.
- All four docs above are committed and internally consistent with the code.

**Out of scope:** Challenge-response liveness (blink, head turn) — that's v2.

**Estimated effort:** 2 weekends.

---

## Phase 5 — Polish and release

**Goal:** Make this findable, readable, and credible to a stranger.

**Scope:**
- A landing page (can be Vercel-hosted, separate from the app) explaining what TANIK is and linking to the demo and repo.
- A technical blog post walking through the architecture and the fusion methodology, with the measured numbers from `docs/performance.md`.
- Posted to dev.to, Hacker News, Turkish tech LinkedIn groups, relevant subreddits.
- Repo pinned on GitHub profile, linked from LinkedIn and CV.
- Targeted outreach: short, peer-to-peer messages to engineers at biometrics vendors asking for technical feedback. Not before this phase is complete. Not to recruiters, not to HR, not as a job pitch.

**Definition of done:**
- Landing page live.
- Blog post published and shared on at least three platforms.
- At least one conversation — via GitHub issues, email, or LinkedIn — with someone working in biometrics, about the project, not about a job.

**Estimated effort:** 2 weekends.

---

## Things explicitly deferred to a theoretical v2 or later

Kept here so they are acknowledged and therefore no longer tempting to sneak into earlier phases.

### Smaller deferrals

- Face recognition as a third modality
- Challenge-response liveness (blink, head turn, smile)
- True iris-PAD using near-infrared hardware features
- Hardware integration with real fingerprint scanners (Suprema, DigitalPersona, etc.)
- Proper HSM-backed template encryption
- Multi-tenant admin, RBAC, audit logging for enterprise
- On-device inference for edge deployments
- Training a custom iris segmentation model
- Contributing upstream to `worldcoin/open-iris`

### Larger deferrals — potential v2 product directions

#### Mobile-phone-as-reader access control

Instead of a kiosk with its own biometric hardware, the user presents their phone to a door, gate, or lock. The phone uses its native secure biometric (Face ID on iOS, BiometricPrompt on Android) to unlock a private key stored in the phone's secure enclave; that key signs a challenge issued by the lock over Bluetooth LE; the lock verifies the signature and opens.

Why this is a distinct product, not a feature:

- Different customer (end consumer / property managers vs. government and enterprise identity buyers).
- Different threat model (decentralized per-device keys vs. centralized server-side templates).
- Different stack (native iOS/Android + BLE firmware vs. web kiosk + backend).
- Different go-to-market (hardware SKU + app vs. platform integration).

Why it's worth preserving the idea anyway:

- The Turkish market has no dominant player in phone-based smart access control; international options (Latch, August, HID Mobile Access) have limited local presence.
- A co-founder with CNC manufacturing capability is already in the picture from an earlier project context, which changes the economics of producing the lock hardware.
- TANIK's server-side fusion and threat-model work transfers conceptually, even if little code does.

Critical technical notes to not forget when revisiting:

- A browser-based (website / PWA) face scan is not viable as the authentication step — there is no hardware attestation that the camera stream is a live person rather than replayed media. Must be a native app using platform biometric APIs.
- The phone's Face ID or fingerprint should unlock the signing key, not be transmitted. The biometric never leaves the secure enclave. This is the same model as FIDO2/WebAuthn and Apple Home Key.
- BLE messages must be challenge-response with a fresh nonce per attempt to resist replay. A $30 BLE sniffer defeats any protocol that doesn't do this.
- Multi-factor by construction: something-you-have (the enrolled phone) plus something-you-are (the biometric that unlocks the enclave).

If this is ever pursued, it is a ground-up new project — it does not extend kiosk TANIK incrementally.

#### Mobile PWA companion to the kiosk

A narrower, more defensible extension: a PWA that pairs with a deployed TANIK kiosk for administrative functions (remote enrollment initiation, viewing one's own access history, admin dashboard on mobile). No biometric authentication done on the phone itself — the phone is just a management surface. This would be a plausible genuine v2 of TANIK, as opposed to the phone-as-reader concept above which is a different product.

---

None of the items in this section are bad ideas. All of them are v2. They do not justify delaying earlier phases.

---

## Current status

**Phase:** 3 — `#41` (fusion endpoint) shipped; `#43` evaluation harness shipped with **preliminary** numbers on small public sets (MMU iris, FVC2002 DB1_B–DB3_B fingerprint pooled + synthetic DB4_B apart — see `docs/performance.md`); calibration stays `placeholder` until a research-grade set arrives. `v0.1.0` launch kit is ready on local `main`, waiting on the owner (OWNER-ACTIONS "Launch: v0.1.0", L1–L8). Local `make demo` is the supported way to run it.

**As of 2026-12-16:** `main` is ahead of `origin/main` and unpushed (the four launch lanes — eval, fp-classpath, first-minute, launch-kit — plus the post-rewrite polish lane all landed locally). Git history was rewritten on 2026-12-15, so commit ids quoted below from before that date are the remapped ones. Backend suite in the shared venv: 107 passed / 25 skipped (the skips are the JVM/fingerprint tests; CI runs them).

**Hosted deployment — offline (checked 2026-12-14):** the Render backend (`tanik.onrender.com`) returns 503 "suspended by its owner", so the hosted client (`tanik.vercel.app`, still up) cannot enrol or verify. The README no longer links them as live. The supported way to try TANIK is local: `make samples && make demo` (Docker), or the offline CLI `python -m tanik_inference.cli match` (no server, no DB). Reviving or replacing hosting is an owner decision (paid hosting), not tracked as Phase 3 work.

**First-minute work (branch `nightlane/tanik-first-minute`, 2026-12-14):** offline match CLI (`bd7bef1`), `scripts/fetch-samples.sh` + tests (`85c1e7b`), `make demo` / `scripts/demo.sh` (`403a776`; cold build + health ~136 s in one run), README first screen rewritten for status honesty.

**Documentation surface (current):** index at [`docs/README.md`](docs/README.md). Nineteen documents in `docs/` plus five outreach drafts in `docs/outreach/`, organised by purpose (start-here / Phase 3 / Phase 4 prep / Phase 5 prep / outreach).

**Phase 3 progress:**
- ✅ `#41` Score normalisation + unified `POST /api/v1/verify`. Piecewise-linear normalisation anchored at the per-modality threshold (engine-native threshold → normalised 0.5), weighted-sum fusion with weights renormalised over the modalities present in the request. New endpoint accepts iris-only, fingerprint-only, or both; returns fused decision plus per-modality breakdown plus an in-band `calibration_status: "placeholder"` honesty signal. New `docs/fusion.md` documents the methodology, the reference (Ross & Jain 2003), and the explicit caveat that weights are placeholder until #43 ships measured numbers. `docs/api-contract.md` updated with the new endpoint definition. New tests: `test_fusion.py` (18 unit tests on the pure normalisation/fusion math) and `test_unified_verify.py` (9 integration tests; skip-guarded on JPype/JVM availability like the existing fingerprint suite). Backend CI green on `1220239` — 39 + 22 tests all pass on CI's JVM-equipped runner.
- ⏳ `#42` Threshold-slider UI on a debug page — **dataset-gated** (DoD: "trades off FAR vs FRR live on the test set"). The UI scaffolding could be built ahead of the dataset, but the DoD cannot be demonstrated until `#43` produces a test set. Decision pending whether to (a) ship UI scaffolding + a DoD-deferred caveat, or (b) wait for the dataset.
- 🟡 `#43` `tests/evaluation/` FAR/FRR/ROC harness — **harness shipped** (pairing, FAR/FRR/EER, Clopper–Pearson intervals, `--write-doc` writes `docs/performance.md`). First numbers are preliminary (4 iris identities; 30 real-sensor fingers from FVC2002 DB1_B–DB3_B, raised from 10 on 2026-12-16 — the FRR at the default threshold rose with the larger set): enough to show the pipeline works, not to move a threshold. Closing `#43` properly still needs a research-grade iris set (`#11`: PolyU stalled, ND-IRIS-0405 refused, CASIA-Iris-V4 pending) and a larger fingerprint set.

**Phase 2 implementation (7 of 7 tasks complete):**
- ✅ SourceAFIS Python binding picked + vendored: JPype1 1.7.0 + sourceafis-java 3.18.1 (Apache 2.0, Maven Central, 181 KB JAR vendored at `apps/inference/tanik_inference/vendor/`). In-process JVM via JPype, mirrors `iris_engine`'s threadpool-offloaded shape (`#34`).
- ✅ `BiometricEngine` Protocol (`engines.py`) — `runtime_checkable` contract with `name`, `template_version()`, `encode(image_bytes, **kwargs)`, `match(probe, gallery)`. Both engines satisfy it structurally; storage refactored to be modality-agnostic (`subjects` table now keyed by `modality` + `template_bytes` + `metadata_json`) (`#36`).
- ✅ Public fingerprint dataset documented: NIST MINEX III validation imagery (U.S. public domain per 17 USC §105). Six images sampled across two subjects; downloaded into the existing gitignored `tests/fixtures/_cache/` and transcoded raw `.gray` → PNG in `conftest.py`. `docs/datasets.md` + a BACKLOG entry for the FVC same-finger gap (`#5`).
- ✅ FingerprintEngine implementation + discrimination tests against MINEX (`#37`). Self-match scores well above SourceAFIS's documented 40 (FMR=0.01%); three parametrised cross-subject pairs all score below it. ISO 19794-2 export deferred to Phase 5 / interop story; native CBOR templates used internally for fidelity.
- ✅ `/api/v1/fingerprint/enroll` + `/verify` endpoints — separate `FingerprintEnrollResponse` / `FingerprintVerifyResponse` schemas (finger_position enum, similarity_score open-ended, threshold env var `TANIK_FINGERPRINT_MATCH_THRESHOLD` default 40.0). Cross-modality lookup returns 404 SUBJECT_NOT_FOUND. `docs/api-contract.md` updated. Seven endpoint tests added (`#38`).
- ✅ Client UI — separate `/fingerprint/enroll` + `/fingerprint/verify` pages (upload-only — webcam capture not feasible for fingerprints), home page restructured to a 4-card grid. Existing iris flows untouched. `EnrollResult` / `VerifyResult` are now discriminated unions; pages narrow by `modality`. Five new Playwright tests; existing 10 still green; `npm run lint` + `npm run build` clean (`#9`).
- ✅ Phase 2 DoD verification (`#10`) — backend workflow green on `960e8a0` (21 iris/storage/validator tests + the full fingerprint suite running against Temurin 17 + JPype1 1.7.0 + the vendored SourceAFIS JAR + MINEX fixtures); client workflow green on `6eb6d93` (15 Playwright tests, 5 of them new). The first push (`6eb6d93`) failed backend with no public-readable detail; the follow-up commit added pytest→`::error::` annotation surfacing for next time and dropped a JPype `convertStrings=False` flag that was the proximate cause.

**Phase 1 status:**
- ✅ Deploy to a public URL (`#32`) — Vercel (client) + Render (backend), deployed 2026-04-26; backend since suspended (see "Hosted deployment" above).
- ⏳ Phase 1 DoD verification (`#33`) — pivot to **local-first dev** as of end of session. User started the iris flow and hit two real bugs (camera resets on keystroke; 25 s timeout on cold-start) — both fixed in `b6a3009`. User has the local-dev terminals queued up; walkthrough resumes from there.

**Open user-action items (SIDE) — all in flight, no blockers from Claude:**
- `#11` Iris evaluation dataset acquisition.
  - **PolyU Cross-Spectral (primary) — STALLED.** Application sent 2026-04-26 (web form; "reply within days"). As of 2026-07-20 it is ~3 months silent — a de-facto stall. Follow-up email drafted (`docs/outreach/polyu-iris-request.md` → "Follow-up") for the owner to send to `[email removed]`.
  - **ND-CVRL honest-ask — REFUSED 2026-07-17.** Replied declining access (compliance office + General Counsel; no path for unaffiliated authors). Anticipated outcome; door closed. See `docs/nd-iris-0405-access.md`.
  - **CASIA-Iris-V4 (NIR) — now activated in parallel** given the PolyU stall. Draft ready at `docs/outreach/casia-iris-request.md`; portal `biometrics.idealtest.org` was 503 on 2026-07-20 (CBSR host `cbsr.ia.ac.cn` was 200) — retry from the owner's network. IIT Delhi (NIR) / UBIRIS.v2 (visible-only, weaker fit for NIR-tuned open-iris) remain further fallbacks.

*The sections below are the 2026-04-27 session log, kept for history; the status above supersedes them.*

**In flight (2026-04):** Phase 1 `#33` walkthrough — user pivoted to local-first dev at the very end of the session. Two terminals queued (uvicorn + npm run dev with the appropriate env vars). The two bug fixes that were blocking the flow shipped in commits `b6f1e10` and `b6a3009`.

**Session ending 2026-04-27 (long session, ~30 commits):**
- Phase 3 `#41` shipped (`1220239`) and CI-verified green.
- Documentation explosion: 16 docs in `docs/` now organised via `docs/README.md` index, plus `OWNER-ACTIONS.md` at repo root + backfilled `CHANGELOG.md`. Includes the full presentation kit (architecture, blog draft, talk deck, glossary, comparison).
- **Iris dataset plan revised twice**: original ND-IRIS-0405 plan hit the institutional-signature wall (solo dev cannot sign as institutional licensee); pivoted to CASIA, then to **PolyU Cross-Spectral** when the user found the IEEE Biometrics Council resources page. PolyU is strictly better fit (web-form application, NIR + visible paired, 12,540 images / 209 subjects). Application sent.
- **Deployed publicly**: tanik.vercel.app + tanik.onrender.com. Caught and fixed a Vercel 404 (Next.js standalone output incompatible with serverless routing — gated on `BUILD_STANDALONE` env var, Docker keeps it on, Vercel leaves it off) and a Render Dockerfile-path misconfiguration. Health endpoint extended with `fingerprint_engine` + `calibration_status` (`b685b66`); home page surfaces the placeholder calibration signal in-band (`a5ca599`).
- **Two real DoD-walkthrough bugs found and fixed**: camera resetting on every keystroke (callback-identity churn through `useEffect` deps — fixed via ref pattern in `WebcamCapture` and `IrisForm`); fetch timeouts surfacing as cryptic AbortError (per-operation timeouts: 15 s health, 60 s pipeline, with cold-start-aware error messages). Commit `b6a3009`.

**Catch-up + Phase 4/5 prep documentation shipped this session** (commits `5f275e2` → `39e4f8a`, plus `1220239` for the actual #41 code):

*Catch-up + #41 (commits `1220239`, `8a9fad2`, `5f275e2`)*
- `docs/architecture.md` — top-to-bottom system walkthrough; doubles as presentation material for biometrics engineers. Sections 1+2+3+8 are the 5-minute version.
- `docs/fusion.md` — Phase 3 fusion methodology + the placeholder caveat.
- `docs/nd-iris-0405-access.md` — actionable step-by-step license-execution checklist for `#11`.
- `CHANGELOG.md` — backfilled from git history in Keep-a-Changelog format.

*Phase 4 prep (commits `848901c`, `39e4f8a`)*
- `docs/threat-model.md` — working draft; scope, attacker model, asset inventory, attack-by-attack table.
- `docs/privacy.md` — working draft; KVKK + GDPR + EU AI Act posture; "templates ARE personal data" precision.
- `docs/pad.md` — Phase 4 PAD skeleton; ISO/IEC 30107 framework + candidate datasets and approaches.
- `docs/admin-api.md` — Phase 4 operator API skeleton; six endpoints under `/api/v1/admin/*`; OIDC + audit log pattern.
- `docs/admin-dashboard.md` — Phase 4 operator UI skeleton; five pages inside the existing Next.js app at `/admin/*`.

*Phase 3 prep (commits `1aaa952`, `086d95e`)*
- `docs/performance.md` — skeleton with every metric `TBD`; will be machine-written by `#43` once data lands.
- `docs/datasets.md` — ND-IRIS-0405 promoted to "license-execution in progress"; FVC composition documented; new "PAD candidates" section (NDIris3D / CASIA-Iris-Fake / LivDet).
- `docs/development.md` — new "Phase 3 fusion" subsection documenting all six `TANIK_FUSION_*` / `TANIK_IRIS_HD_*` / `TANIK_FINGERPRINT_SCORE_CEIL` env vars.

*Doc consistency (commit `8339df3`)*
- `docs/sequence-flow.md` — was iris-only and stale; added fingerprint enroll/verify diagrams + the unified verify diagram (parallel iris/fingerprint pipelines → normalise → fuse → in-band placeholder calibration signal).

*Phase 5 prep (commit `c8ff1d2`)*
- `docs/blog-post-draft.md` — full-length tech-blog draft reshaping `architecture.md` for a non-academic biometric-engineer audience. Three suggested titles; "what I'd love feedback on" closing with three concrete questions for industry readers. Publishable when the author wants.
- `BACKLOG.md` — three new entries surfaced this session (`#42`'s dataset gate; in-band placeholder→calibrated promotion; cross-modality subject linking for Phase 4).

**Next concrete action.** Resume the local-first DoD walkthrough (`#33`). Two terminals:

```
# Terminal 1 — backend
cd /Users/ayberkbaytok/tanik && \
  TANIK_CORS_ALLOW_ORIGINS=http://localhost:3000 \
  /Users/ayberkbaytok/tanik/.venv/bin/uvicorn \
  --app-dir apps/inference \
  tanik_inference.main:app --reload --port 8000

# Terminal 2 — client
cd /Users/ayberkbaytok/tanik/apps/client && \
  NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 \
  npm run dev
```

Visit `http://localhost:3000`, click Enroll iris, type display name (camera should now stay live — bug fix `b6a3009`), capture, submit. Then verify against the returned `subject_id`. Once the iris flow works locally, `#33` closes and Phase 1 is fully done.

Beyond `#33`, everything else is in waiting:
- `#11` PolyU + ND-CVRL emails sent — waiting on replies.
- `#42` / `#43` dataset-gated — wait for PolyU.
- Phase 4 / 5 — phase-gate; do not start until Phase 3 closes.

See `OWNER-ACTIONS.md` for the full owner-side checklist (now updated to reflect PolyU as primary).

**Honest gap noted in DoD walkthrough:** the literal "same finger across two impressions matches" assertion is not verified. The MINEX validation set ships only one impression per finger, so the test suite covers (a) self-match (identical bytes) and (b) different-finger pairs across subjects. Genuine vs impostor pairing needs an FVC-style dataset, recorded in `BACKLOG.md` as a Phase 3 prerequisite.

> Phase-gate note: Phase 2 was started with Phase 1 `#32`/`#33` still open, a deliberate exception the author signed off on (deploy paused on author's decision, not a technical blocker). Phase 2 itself is closed against ROADMAP's stated DoD modulo the FVC same-finger-pair gap above, which is a dataset constraint not a code constraint.
