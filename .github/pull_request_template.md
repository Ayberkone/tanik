## What and why

<!-- One or two sentences. Link the issue if there is one. -->

## How it was tested

<!-- Commands you ran and what you saw: pytest, npm run test:e2e, make demo + curl, ... -->

## Checklist

- [ ] Backend tests pass (`.venv/bin/pytest apps/inference/tests`) and/or client lint + build + e2e pass
- [ ] New behaviour has a test
- [ ] If the API changed, `docs/api-contract.md` changed in this PR
- [ ] Docs that this change makes untrue are updated in this PR
- [ ] No accuracy number typed by hand. FAR/FRR/latency figures come only from the harness (`tests/evaluation/`) into `docs/performance.md`
- [ ] No raw biometric image written to disk or logged; no real people's biometrics added to the repo
- [ ] No new ML dependency, analytics or telemetry
- [ ] Fits the current roadmap phase, or explains why it should be pulled forward
