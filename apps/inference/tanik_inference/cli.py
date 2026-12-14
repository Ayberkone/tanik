"""Offline match CLI: compare two image files without a server or a database.

    python -m tanik_inference.cli match --modality iris A.png B.png
    python -m tanik_inference.cli match --modality fingerprint A.png B.png --json

It runs the same engines (`iris_engine` / `fingerprint_engine`), the same
magic-byte validation and the same thresholds (`TANIK_IRIS_MATCH_THRESHOLD`,
`TANIK_FINGERPRINT_MATCH_THRESHOLD`) as the HTTP API, so a result here is the
result the API would give for an enroll-A / verify-B pair. Images are read
into memory only; nothing is written to disk and nothing is enrolled.

Exit codes follow the `grep`/`cmp` convention so the command composes in
scripts: 0 = match, 1 = no match, 2 = error (unreadable file, rejected image,
pipeline failure).

Engines: iris via Worldcoin `open-iris` (Hamming distance, lower is more
similar); fingerprint via SourceAFIS (similarity score, higher is more
similar; needs Java 17 + JPype). The default thresholds are the configured
defaults (see config.py), not values calibrated on TANIK's own data — see
docs/performance.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .config import settings
from .errors import APIError
from .validators import validate_image_bytes

EXIT_MATCH = 0
EXIT_NO_MATCH = 1
EXIT_ERROR = 2

logger = logging.getLogger(__name__)


class CLIError(Exception):
    """A user-facing failure: printed without a traceback, exit code 2."""


def _read_image(path: Path) -> bytes:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise CLIError(f"cannot read {path}: {exc.strerror or exc}") from exc
    try:
        validate_image_bytes(data)
    except APIError as exc:
        raise CLIError(f"{path}: {exc.message}") from exc
    return data


async def _match_iris(a: bytes, b: bytes, eye_side: str) -> float:
    from . import iris_engine

    templates = []
    for label, data in (("A", a), ("B", b)):
        template, err = await iris_engine.encode(data, eye_side=eye_side, image_id=f"cli:{label}")
        if template is None:
            raise CLIError(f"iris pipeline failed on image {label}: {err}")
        templates.append(template)
    return await iris_engine.match(templates[1], templates[0])


async def _match_fingerprint(a: bytes, b: bytes) -> float:
    from . import fingerprint_engine

    templates = []
    for label, data in (("A", a), ("B", b)):
        try:
            template, err = await fingerprint_engine.encode(data)
        except ImportError as exc:
            raise CLIError(
                "fingerprint matching needs JPype1 and Java 17 (SourceAFIS runs on the JVM): "
                f"{exc}"
            ) from exc
        if template is None:
            raise CLIError(f"fingerprint pipeline failed on image {label}: {err}")
        templates.append(template)
    return await fingerprint_engine.match(templates[1], templates[0])


def run_match(
    modality: str,
    path_a: Path,
    path_b: Path,
    *,
    eye_side: str = "left",
    threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """Compare image A (treated as the enrolled sample) with image B (the probe)."""
    a = _read_image(path_a)
    b = _read_image(path_b)

    if modality == "iris":
        thr = settings.iris_match_threshold if threshold is None else threshold
        # open-iris returns numpy scalars; coerce so JSON output works.
        distance = float(asyncio.run(_match_iris(a, b, eye_side)))
        from . import iris_engine

        return {
            "modality": "iris",
            "engine": iris_engine.template_version(),
            "metric": "hamming_distance",
            "score": distance,
            "threshold": thr,
            "rule": "match if score < threshold",
            "matched": bool(distance < thr),
        }

    thr = settings.fingerprint_match_threshold if threshold is None else threshold
    from . import fingerprint_engine

    # Start the JVM here, on the main thread, before asyncio.run hands the
    # work to a thread pool; see fingerprint_engine.start_jvm for the exit hang
    # this prevents.
    try:
        fingerprint_engine.start_jvm()
    except ImportError as exc:
        raise CLIError(
            "fingerprint matching needs JPype1 and Java 17 (SourceAFIS runs on the JVM): "
            f"{exc}"
        ) from exc
    score = float(asyncio.run(_match_fingerprint(a, b)))

    return {
        "modality": "fingerprint",
        "engine": fingerprint_engine.template_version(),
        "metric": "sourceafis_score",
        "score": score,
        "threshold": thr,
        "rule": "match if score >= threshold",
        "matched": bool(score >= thr),
    }


def _format_text(result: Dict[str, Any], path_a: Path, path_b: Path) -> str:
    decision = "MATCH" if result["matched"] else "NO MATCH"
    return "\n".join(
        [
            f"modality   {result['modality']} ({result['engine']})",
            f"images     A={path_a}  B={path_b}",
            f"score      {result['score']:.4f}  ({result['metric']})",
            f"threshold  {result['threshold']}  ({result['rule']})",
            f"decision   {decision}",
        ]
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tanik",
        description="TANIK offline tools. No server, no database; images stay in memory.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    m = sub.add_parser(
        "match",
        help="compare two images with the same engine and threshold the API uses",
        description=(
            "Compare image A (as if enrolled) with image B (as if presented at verify). "
            "Exit 0 = match, 1 = no match, 2 = error."
        ),
    )
    m.add_argument("image_a", type=Path, help="first image (PNG/JPEG/BMP)")
    m.add_argument("image_b", type=Path, help="second image (PNG/JPEG/BMP)")
    m.add_argument("--modality", choices=("iris", "fingerprint"), default="iris")
    m.add_argument(
        "--eye-side", choices=("left", "right"), default="left", help="iris only (default: left)"
    )
    m.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="override the configured threshold for this run",
    )
    m.add_argument("--json", action="store_true", help="print a JSON object instead of text")
    return parser


def _report_error(message: str, as_json: bool) -> int:
    if as_json:
        print(json.dumps({"error": message}))
    else:
        print(f"error: {message}", file=sys.stderr)
    return EXIT_ERROR


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_parser().parse_args(argv)

    try:
        result = run_match(
            args.modality,
            args.image_a,
            args.image_b,
            eye_side=args.eye_side,
            threshold=args.threshold,
        )
    except CLIError as exc:
        return _report_error(str(exc), args.json)
    except Exception as exc:  # noqa: BLE001 - any engine crash must not exit 1 ("no match")
        # Unexpected failure (e.g. the JVM refusing to start on Java < 17, an
        # open-iris internal error). Without this, Python would exit 1, which
        # this CLI documents as "no match". Traceback goes to stderr via logging
        # so stdout stays clean JSON under --json.
        logger.error("unexpected failure during match", exc_info=True)
        return _report_error(f"unexpected {type(exc).__name__}: {exc}", args.json)

    if args.json:
        print(json.dumps({"image_a": str(args.image_a), "image_b": str(args.image_b), **result}))
    else:
        print(_format_text(result, args.image_a, args.image_b))
    return EXIT_MATCH if result["matched"] else EXIT_NO_MATCH


def _entrypoint(argv: Optional[List[str]] = None) -> None:
    sys.exit(main(argv))


if __name__ == "__main__":
    _entrypoint()
