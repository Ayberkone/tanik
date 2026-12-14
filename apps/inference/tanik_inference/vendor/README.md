# Vendored third-party JARs

The TANIK inference service calls SourceAFIS (Java) in-process via JPype. The
SourceAFIS JAR is checked into the repository and the Python wheel ships it as
package data.

It is the plain Maven artifact, not a fat jar: the JVM also needs SourceAFIS's
13 runtime-dependency jars (jackson, fastutil, …). Those are **not** committed.
`sourceafis_deps.py` pins each one by SHA-1 and fetches them from Maven Central
(bounded: 60 s timeout, 30 MB cap per jar; a checksum mismatch is an error):

- local dev: `python -m tanik_inference.vendor.sourceafis_deps fetch` → `vendor/deps/` (gitignored)
- Docker: the builder stage fetches into `/opt/sourceafis-deps`, the runtime
  image copies them and sets `TANIK_SOURCEAFIS_DEPS_DIR` to that path

So a Docker build needs network access to Maven Central once (the layer is cached
afterwards). `fingerprint_engine.jvm_classpath` refuses to start the JVM, naming
the missing jars, if any is absent or fails its checksum.

## sourceafis-3.18.1.jar

| | |
|---|---|
| Source | https://repo1.maven.org/maven2/com/machinezoo/sourceafis/sourceafis/3.18.1/sourceafis-3.18.1.jar |
| Coordinates | `com.machinezoo.sourceafis:sourceafis:3.18.1` |
| Size | 181,525 bytes |
| SHA-256 | `850582c842a7c7bf4ab87d8e8785674d9e092eb379a021d46bc053d2fc6028c0` |
| License | Apache License 2.0 |
| Upstream | https://sourceafis.machinezoo.com/ — https://github.com/robertvazan/sourceafis-java |

To verify the file matches what is documented above:

```sh
shasum -a 256 sourceafis-3.18.1.jar
```

## Updating

To bump the version: download the new JAR from Maven Central, replace the file,
update the version in:

- `tanik_inference/fingerprint_engine.py` (`_SOURCEAFIS_VERSION`)
- `tanik_inference/vendor/__init__.py` (`SOURCEAFIS_JAR`)
- This file (size, hash, source URL)
- `sourceafis_deps.py` (`DEPS`): the new release's compile-scope dependencies
  from its Maven Central POM, plus their runtime deps, each with its SHA-1

Then rerun `pytest -k fingerprint_engine` to confirm the JVM still loads it.
