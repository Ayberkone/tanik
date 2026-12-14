# Security policy

## What TANIK is, for security purposes

TANIK is a **reference system**, not a production deployment. It has no authentication, no liveness / presentation-attack detection, no template encryption at rest and no replay protection. Those gaps are documented in [`README.md`](README.md) and [`docs/threat-model.md`](docs/threat-model.md). Reporting one of them is welcome as a discussion, but it is not a vulnerability: the system doesn't claim to defend against it.

Please don't run TANIK on real people's biometrics in a setting where a breach would hurt them.

## What counts as a vulnerability

Things that break a claim the project *does* make, for example:

- a raw biometric image is written to disk or logged (the project claims images stay in request memory only);
- upload validation can be bypassed (files are meant to be checked by magic bytes, not the `Content-Type` header), or a crafted file crashes or takes over the inference service;
- a template or subject record leaks across requests or through an API response it should not appear in;
- a dependency pin pulls in a known-exploitable version;
- the Docker images or compose file expose a service or secret they should not.

## How to report

Use GitHub's private reporting: on the repository page, open the **Security** tab and choose **Report a vulnerability**. That opens a private advisory only the maintainer can see.

If that option is unavailable, open a normal issue that says only "security report, please get in touch", with no details, and the maintainer will arrange a private channel.

Please include what you ran (commit, `make demo` or native, OS), the steps, and what you expected versus what happened.

## What to expect

This is a one-maintainer, spare-time project. You should get an acknowledgement within about a week. Fixes land on `main`; there are no supported back-ported versions. With your permission you will be credited in the fix commit and [`CHANGELOG.md`](CHANGELOG.md).
