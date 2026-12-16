# Releasing TANIK

Owner steps. Nothing here is automated: a session tags or publishes only when the owner asks for it in that session (v0.1.0 was done that way).

## Before tagging

1. `main` is pushed and CI is green on the commit you will tag (GitHub → Actions).
2. The version string agrees in all three places:
   ```bash
   grep -n '^version' apps/inference/pyproject.toml
   grep -n '__version__' apps/inference/tanik_inference/__init__.py
   grep -n '"version"' apps/client/package.json
   ```
3. In `CHANGELOG.md`, the section for this version exists. Replace its heading's "(date set when the owner tags it)" with the date, e.g. `## [0.1.0] — 2026-12-20`, and commit it.
4. If the evaluation pipeline changed since the last run, regenerate the numbers first (`tests/evaluation/run_evaluation.py … --write-doc`). Release notes never quote a number that `docs/performance.md` doesn't hold.

## Tag and release

```bash
git checkout main && git pull
git tag -a v0.1.0 -m "TANIK v0.1.0"
git push origin v0.1.0
```

Then on GitHub: **Releases → Draft a new release → choose tag `v0.1.0`**. Title: `v0.1.0 — first tagged snapshot`. Paste the notes below. Leave "Set as a pre-release" **unticked** (the version number already says 0.x) and leave the auto-generated notes off.

## Release notes for v0.1.0 (paste as-is)

```markdown
First tagged snapshot of TANIK, an open-source reference kiosk that verifies identity with iris + fingerprint. It is a reference system for learning and review, not a product.

**Try it in a minute** (needs Docker, curl, python3):

    git clone https://github.com/Ayberkone/tanik && cd tanik
    make samples   # public iris + fingerprint samples -> ./samples
    make demo      # builds + starts both services, prints URLs and a curl example
    make down

No Docker? With the Python 3.10 backend installed, `python -m tanik_inference.cli match --modality iris A.png B.png` runs the same engines offline.

**What's in it**
- Enrol + verify for iris ([worldcoin/open-iris](https://github.com/worldcoin/open-iris)) and fingerprint ([SourceAFIS](https://sourceafis.machinezoo.com/) 3.18.1), over HTTP and in a Next.js client. Only templates are stored, never raw images.
- `POST /api/v1/verify` fuses both modalities. Its calibration is a placeholder, and every response says so (`calibration_status: "placeholder"`).
- An evaluation harness that reports FAR/FRR/EER with 95 % confidence intervals and writes `docs/performance.md`. The first numbers come from small public sets (4 iris identities; 30 fingers from three real fingerprint sensors). They show the pipeline works; they are not a real-world accuracy claim. Read them, with sample sizes, in [docs/performance.md](https://github.com/Ayberkone/tanik/blob/main/docs/performance.md).

**Known limits**
- No liveness / presentation-attack detection yet: a printed photo of an enrolled iris will match.
- The public fingerprint samples have one impression per finger, so the fingerprint demo can only show a correct non-match.
- No authentication, no template encryption at rest, no replay protection. See [docs/threat-model.md](https://github.com/Ayberkone/tanik/blob/main/docs/threat-model.md).

Full list: [CHANGELOG.md](https://github.com/Ayberkone/tanik/blob/main/CHANGELOG.md) (section 0.1.0). Feedback welcome, especially "I ran it" reports and questions about the evaluation (there's an issue template for each).
```

## After releasing

- Open a new empty `## [Unreleased]` section in `CHANGELOG.md` if it isn't already there.
- Next version: bump all three version strings in one commit (`0.1.0` → `0.2.0` for a phase's worth of features, `0.1.1` for fixes only), then repeat this file.
