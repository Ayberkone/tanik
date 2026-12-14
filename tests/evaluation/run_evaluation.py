"""Run the TANIK evaluation harness on one dataset and write its results.

Usage (from the repo root; add ``--write-doc`` to regenerate docs/performance.md,
or run ``--write-doc`` alone to regenerate it from existing summaries)::

    PYTHONPATH=apps/inference python tests/evaluation/run_evaluation.py \\
        --modality iris --dataset mmu --path /path/to/mmu --out tests/evaluation/results

Writes, under ``<out>/<dataset>/``:

``scores.csv``
    One row per scored pair: ``a,b,genuine,score`` (paths relative to
    ``--path``; scores are the engine's native scale — Hamming distance for
    iris, SourceAFIS similarity for fingerprint).
``summary.json``
    Dataset counts (subjects, identities, images, encode failures,
    genuine/impostor pairs), the metrics from ``metrics.summarize`` (FAR/FRR
    at the configured threshold with 95 % Clopper–Pearson intervals, EER,
    FAR at fixed FRR points), engine version, runtime. ``docs/performance.md``
    is generated from this file, never typed by hand.
``cache.json``
    Templates (base64) and pair scores, keyed by file path + size + mtime and
    the engine's template version, so a rerun only encodes new or changed
    images. Templates are personal data: ``<out>`` must stay gitignored
    (``tests/evaluation/results/`` is). Raw images are never copied.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import csv
import datetime as _dt
import json
import logging
import platform
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from adapters import ADAPTERS
from harness import Sample, build_pairs, collect_samples, encode_all, score_pairs
from metrics import summarize

log = logging.getLogger("tanik.evaluation")

DEFAULT_OUT = Path(__file__).resolve().parent / "results"
# tests/evaluation/ -> repo root; falls back to this folder when the script is
# run from a copy mounted elsewhere (e.g. /eval inside the Docker image).
_HERE = Path(__file__).resolve().parent
REPO_ROOT = _HERE.parents[1] if len(_HERE.parents) > 1 else _HERE
DEFAULT_DOC = REPO_ROOT / "docs" / "performance.md"
CACHE_FORMAT = 1


def load_engine(modality: str):
    """Import the real engine lazily so ``--help`` works without open-iris/JPype."""
    if modality == "iris":
        from tanik_inference import iris_engine as engine
    elif modality == "fingerprint":
        from tanik_inference import fingerprint_engine as engine
    else:  # argparse choices make this unreachable
        raise ValueError(modality)
    return engine


def default_threshold(modality: str) -> Tuple[float, bool]:
    """(threshold, higher_is_better) from the service's own settings, so the
    harness evaluates exactly what the running service would decide."""
    from tanik_inference.config import Settings

    s = Settings()
    if modality == "iris":
        return s.iris_match_threshold, False  # Hamming distance: lower = closer
    return s.fingerprint_match_threshold, True  # SourceAFIS: higher = closer


# --- cache -------------------------------------------------------------------


def _fingerprint(sample: Sample) -> str:
    st = sample.path.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


def load_cache(path: Path, engine_version: str) -> Dict[str, object]:
    empty = {"format": CACHE_FORMAT, "engine_version": engine_version, "templates": {}, "scores": {}}
    if not path.exists():
        return empty
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        log.warning("cache %s unreadable; starting fresh", path)
        return empty
    if data.get("format") != CACHE_FORMAT or data.get("engine_version") != engine_version:
        log.info("cache %s is for another engine/format; starting fresh", path)
        return empty
    return data


def cached_templates(cache: Dict[str, object], samples: List[Sample]) -> Dict[str, bytes]:
    out: Dict[str, bytes] = {}
    stored = cache["templates"]
    for s in samples:
        entry = stored.get(s.key)
        if entry and entry["fp"] == _fingerprint(s):
            out[s.key] = base64.b64decode(entry["tpl"])
    return out


def cached_scores(
    cache: Dict[str, object], templates_fresh: Dict[str, bool]
) -> Dict[Tuple[str, str], float]:
    """Pair scores whose both templates came from the cache unchanged."""
    out: Dict[Tuple[str, str], float] = {}
    for k, v in cache["scores"].items():
        a, b = k.split("\t")
        if templates_fresh.get(a) is False and templates_fresh.get(b) is False:
            out[(a, b)] = v
    return out


def save_cache(
    path: Path,
    engine_version: str,
    samples: List[Sample],
    templates: Dict[str, bytes],
    scores: Dict[Tuple[str, str], float],
) -> None:
    by_key = {s.key: s for s in samples}
    data = {
        "format": CACHE_FORMAT,
        "engine_version": engine_version,
        "templates": {
            k: {"fp": _fingerprint(by_key[k]), "tpl": base64.b64encode(t).decode("ascii")}
            for k, t in templates.items()
            if k in by_key
        },
        "scores": {f"{a}\t{b}": v for (a, b), v in scores.items()},
    }
    path.write_text(json.dumps(data))


# --- run ---------------------------------------------------------------------


def _rel(key: str, root: Path) -> str:
    try:
        return Path(key).relative_to(root).as_posix()
    except ValueError:
        return Path(key).name


async def evaluate(
    engine,
    samples: List[Sample],
    *,
    root: Path,
    out_dir: Path,
    dataset: str,
    modality: str,
    threshold: float,
    higher_is_better: bool,
    source_label: Optional[str] = None,
    labels_persons: bool = True,
) -> Dict[str, object]:
    t0 = time.monotonic()
    version = engine.template_version()
    cache_path = out_dir / "cache.json"
    cache = load_cache(cache_path, version)

    reused = cached_templates(cache, samples)
    enc = await encode_all(engine, samples, cache=reused)
    fresh = {k: k not in reused for k in enc.templates}
    score_cache = cached_scores(cache, fresh)
    n_cached_scores = len(score_cache)
    t_encode = time.monotonic() - t0

    gen_pairs, imp_pairs = build_pairs(samples)
    genuine = await score_pairs(engine, gen_pairs, enc.templates, score_cache)
    impostor = await score_pairs(engine, imp_pairs, enc.templates, score_cache)
    runtime = time.monotonic() - t0
    save_cache(cache_path, version, samples, enc.templates, score_cache)

    with (out_dir / "scores.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["a", "b", "genuine", "score"])
        for pair, score in genuine + impostor:
            w.writerow([_rel(pair.a.key, root), _rel(pair.b.key, root), int(pair.genuine), repr(score)])

    enrolled = [s for s in samples if s.key in enc.templates]
    summary: Dict[str, object] = {
        "dataset": dataset,
        "modality": modality,
        "engine_version": version,
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "protocol": "all-vs-all unordered pairs; identity = (subject, eye side | finger)",
        "source_folder": root.name,
        "source_label": source_label,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(terse=True),
            "machine": platform.machine(),
        },
        "counts": {
            "images": len(samples),
            "images_encoded": len(enrolled),
            "encode_failures": len(enc.failures),
            # None = the layout has no person id; never count fingers as people.
            "subjects": len({s.subject for s in samples}) if labels_persons else None,
            "identities": len({s.identity for s in samples}),
            "genuine_pairs_possible": len(gen_pairs),
            "impostor_pairs_possible": len(imp_pairs),
        },
        "encode_failures": {_rel(k, root): v for k, v in sorted(enc.failures.items())},
        "runtime_seconds": {
            "total": round(runtime, 2),
            "encode": round(t_encode, 2),
            "templates_from_cache": len(reused),
            "scores_from_cache": n_cached_scores,
        },
        "metrics": None,
    }
    if genuine and impostor:
        g, i = [s for _, s in genuine], [s for _, s in impostor]
        summary["score_range"] = {"genuine": [min(g), max(g)], "impostor": [min(i), max(i)]}
        summary["metrics"] = summarize(
            g,
            i,
            higher_is_better=higher_is_better,
            threshold=threshold,
        )
    else:
        summary["metrics_unavailable"] = "need at least one genuine and one impostor pair that encoded"
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Score a biometric dataset with TANIK's engines and write FAR/FRR/EER results.",
    )
    p.add_argument("--modality", choices=["iris", "fingerprint"])
    p.add_argument("--dataset", choices=sorted(ADAPTERS), help="filename layout adapter")
    p.add_argument("--path", type=Path, help="dataset folder (read-only; never copied)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"results root (default: {DEFAULT_OUT})")
    p.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="decision threshold (default: the service's TANIK_*_MATCH_THRESHOLD setting)",
    )
    p.add_argument(
        "--source-label",
        default=None,
        help="exact release name printed in docs/performance.md, e.g. 'FVC2002 DB1_B' "
        "(FVC: inferred from an FVC2000/2002/2004 folder in --path, otherwise required)",
    )
    p.add_argument("--limit", type=int, default=None, help="use only the first N images (smoke runs)")
    p.add_argument(
        "--jar-dir",
        type=Path,
        default=None,
        help="fingerprint only: folder with SourceAFIS's dependency jars (python -m tanik_inference.vendor.sourceafis_deps fetch DIR); "
        "the JVM is started with them because the vendored jar is not self-contained",
    )
    p.add_argument(
        "--write-doc",
        action="store_true",
        help="rewrite the generated block of docs/performance.md from every <out>/*/summary.json "
        "(after the run, if --modality/--dataset/--path are also given)",
    )
    p.add_argument("--doc", type=Path, default=DEFAULT_DOC, help=f"doc to rewrite (default: {DEFAULT_DOC})")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    run_args = (args.modality, args.dataset, args.path)
    if any(a is None for a in run_args) and not (args.write_doc and all(a is None for a in run_args)):
        p.error("--modality, --dataset and --path are required (or use --write-doc alone)")
    return args


def git_commit(repo: Path) -> str:
    """Short HEAD SHA, marked '+dirty' when tests/evaluation has uncommitted changes."""
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--", "tests/evaluation"],
            cwd=repo, capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return sha + ("+dirty" if dirty else "")


_FVC_YEAR = re.compile(r"fvc[ _-]?(2000|2002|2004)", re.IGNORECASE)


def infer_source_label(dataset: str, root: Path) -> Optional[str]:
    """'FVC2002 DB1_B' from a path like .../fvc2002/DB1_B; None when it cannot be told.

    FVC2000, FVC2002 and FVC2004 each ship different DB1..DB4 sets, so a folder
    name like ``DB1_B`` alone does not say which data was measured.
    """
    if dataset != "fvc":
        return None
    for part in reversed(root.parts):
        m = _FVC_YEAR.search(part)
        if m:
            return f"FVC{m.group(1)} {root.name}"
    return None


def write_doc_cmd(args: argparse.Namespace) -> int:
    from perf_doc import write_doc

    n = write_doc(args.doc, args.out, commit=git_commit(REPO_ROOT))
    print(f"wrote {n} measured dataset(s) from {args.out} into {args.doc}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(message)s")
    if args.modality is None:  # --write-doc alone
        return write_doc_cmd(args)
    adapter = ADAPTERS[args.dataset]
    if adapter.modality != args.modality:
        print(f"dataset {args.dataset!r} is {adapter.modality}, not {args.modality}", file=sys.stderr)
        return 2
    root = args.path.resolve()
    if not root.is_dir():
        print(f"--path {root} is not a directory", file=sys.stderr)
        return 2
    samples = collect_samples(root, adapter.rule, adapter.extensions)
    if args.limit is not None:
        samples = samples[: max(0, args.limit)]
    if not samples:
        print(f"no {args.dataset} images found under {root}", file=sys.stderr)
        return 1

    source_label = args.source_label or infer_source_label(args.dataset, root)
    if args.dataset == "fvc" and not source_label:
        print(
            "FVC2000, FVC2002 and FVC2004 ship different DB*_B sets; pass --source-label "
            "(e.g. 'FVC2002 DB1_B') so the results name the release",
            file=sys.stderr,
        )
        return 2

    threshold, higher = default_threshold(args.modality)
    if args.threshold is not None:
        threshold = args.threshold
    out_dir = args.out / args.dataset
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.modality == "fingerprint" and args.jar_dir is not None:
        from sourceafis_deps import start_jvm

        start_jvm(args.jar_dir.resolve())
    engine = load_engine(args.modality)
    summary = asyncio.run(
        evaluate(
            engine,
            samples,
            root=root,
            out_dir=out_dir,
            dataset=args.dataset,
            modality=args.modality,
            threshold=threshold,
            higher_is_better=higher,
            source_label=source_label,
            labels_persons=adapter.labels_persons,
        )
    )
    c = summary["counts"]
    print(
        f"{args.dataset}: {c['images']} images, "
        f"{c['subjects'] if c['subjects'] is not None else 'unlabelled'} subjects, {c['identities']} identities, "
        f"{c['encode_failures']} encode failures; runtime {summary['runtime_seconds']['total']}s"
    )
    m = summary["metrics"]
    if m:
        print(
            f"pairs: {m['genuine_pairs']} genuine / {m['impostor_pairs']} impostor; "
            f"EER {m['eer']['eer']:.4f} at threshold {m['eer']['threshold']}"
        )
    print(f"wrote {out_dir}/summary.json and scores.csv")
    if args.write_doc:
        return write_doc_cmd(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
