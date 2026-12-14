"""Offline match CLI (`python -m tanik_inference.cli match ...`).

Iris cases run against the same Worldcoin fixtures as test_iris_endpoints.py
and must agree with the API: same-subject pair matches, cross-subject pair
does not. Fingerprint cases are skip-guarded exactly like the existing JVM
suite (JPype1 + a JVM on PATH).
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tanik_inference import cli

APP_DIR = Path(__file__).resolve().parents[1]


def _run(capsys, *argv: str):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_iris_same_subject_matches_json(capsys, iris_fixtures):
    code, out, _ = _run(
        capsys, "match", "--modality", "iris", "--json",
        str(iris_fixtures["subject_1_a"]), str(iris_fixtures["subject_1_b"]),
    )
    body = json.loads(out)
    assert code == cli.EXIT_MATCH
    assert body["matched"] is True
    assert body["modality"] == "iris"
    assert body["metric"] == "hamming_distance"
    assert body["engine"].startswith("open-iris/")
    assert body["score"] < body["threshold"]


def test_iris_cross_subject_does_not_match(capsys, iris_fixtures):
    code, out, _ = _run(
        capsys, "match", "--json",
        str(iris_fixtures["subject_1_a"]), str(iris_fixtures["subject_2_a"]),
    )
    body = json.loads(out)
    assert code == cli.EXIT_NO_MATCH
    assert body["matched"] is False
    assert body["score"] >= body["threshold"]


def test_iris_text_output_and_threshold_override(capsys, iris_fixtures):
    # Threshold 0.0 can never be beaten by a Hamming distance, so even the
    # genuine pair must come back NO MATCH — proves --threshold is honoured.
    code, out, _ = _run(
        capsys, "match", "--threshold", "0.0",
        str(iris_fixtures["subject_1_a"]), str(iris_fixtures["subject_1_b"]),
    )
    assert code == cli.EXIT_NO_MATCH
    assert "decision   NO MATCH" in out
    assert "hamming_distance" in out
    assert "threshold  0.0" in out


def test_missing_file_is_error(capsys, tmp_path):
    code, _, err = _run(capsys, "match", str(tmp_path / "nope.png"), str(tmp_path / "nope2.png"))
    assert code == cli.EXIT_ERROR
    assert "cannot read" in err


def test_non_image_rejected_by_magic_bytes(capsys, tmp_path, iris_fixtures):
    fake = tmp_path / "fake.png"
    fake.write_bytes(b"this is not an image")
    code, out, _ = _run(capsys, "match", "--json", str(fake), str(iris_fixtures["subject_1_a"]))
    assert code == cli.EXIT_ERROR
    assert "error" in json.loads(out)


@pytest.mark.parametrize("as_json", [False, True])
def test_unexpected_engine_exception_exits_error_not_no_match(
    capsys, monkeypatch, iris_fixtures, as_json
):
    """An engine crash (not a CLIError) must exit 2, never 1 ("no match")."""
    from tanik_inference import iris_engine

    async def boom(*_a, **_k):
        raise RuntimeError("JVM failed to start")

    monkeypatch.setattr(iris_engine, "encode", boom)
    argv = ["match"] + (["--json"] if as_json else []) + [
        str(iris_fixtures["subject_1_a"]), str(iris_fixtures["subject_1_b"]),
    ]
    code, out, err = _run(capsys, *argv)
    assert code == cli.EXIT_ERROR
    if as_json:
        body = json.loads(out)  # stdout stays valid JSON; traceback is on stderr
        assert "RuntimeError" in body["error"]
        assert "matched" not in body
    else:
        assert "error: unexpected RuntimeError: JVM failed to start" in err
        assert "NO MATCH" not in out


def test_module_entrypoint_runs(tmp_path):
    """`python -m tanik_inference.cli` works as a process (exit code wiring)."""
    proc = subprocess.run(
        [sys.executable, "-m", "tanik_inference.cli", "match", str(tmp_path / "a"), str(tmp_path / "b")],
        cwd=APP_DIR, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == cli.EXIT_ERROR
    assert "cannot read" in proc.stderr


_fp_skip = None
if importlib.util.find_spec("jpype") is None:
    _fp_skip = "JPype1 not installed; SourceAFIS cannot run."
elif shutil.which("java") is None:
    _fp_skip = "No JVM on PATH; SourceAFIS cannot run."
needs_jvm = pytest.mark.skipif(_fp_skip is not None, reason=_fp_skip or "")


def _write(tmp_path: Path, name: str, data: bytes) -> str:
    p = tmp_path / name
    p.write_bytes(data)
    return str(p)


@needs_jvm
def test_fingerprint_self_match(capsys, tmp_path, fingerprint_bytes):
    img = _write(tmp_path, "a.png", fingerprint_bytes["subject_a001_right_index"])
    code, out, _ = _run(capsys, "match", "--modality", "fingerprint", "--json", img, img)
    body = json.loads(out)
    assert code == cli.EXIT_MATCH
    assert body["engine"] == "sourceafis/3.18.1"
    assert body["score"] >= body["threshold"]


@needs_jvm
def test_fingerprint_distinct_fingers_do_not_match(capsys, tmp_path, fingerprint_bytes):
    a = _write(tmp_path, "a.png", fingerprint_bytes["subject_a001_right_index"])
    b = _write(tmp_path, "b.png", fingerprint_bytes["subject_a002_left_index"])
    code, out, _ = _run(capsys, "match", "--modality", "fingerprint", "--json", a, b)
    assert code == cli.EXIT_NO_MATCH
    assert json.loads(out)["matched"] is False


@needs_jvm
def test_fingerprint_module_entrypoint_exits(tmp_path, fingerprint_bytes):
    """The fingerprint CLI exits after printing, as a real process.

    Regression: the JVM used to start on a thread-pool worker, and JPype's
    exit hook then hung the process forever after the result was printed.
    In-process tests can't see that, so this runs a subprocess with a timeout.
    """
    a = _write(tmp_path, "a.png", fingerprint_bytes["subject_a001_right_index"])
    b = _write(tmp_path, "b.png", fingerprint_bytes["subject_a002_left_index"])
    proc = subprocess.run(
        [sys.executable, "-m", "tanik_inference.cli", "match", "--modality", "fingerprint", a, b],
        cwd=APP_DIR, capture_output=True, text=True, timeout=180,
    )
    assert proc.returncode == cli.EXIT_NO_MATCH, proc.stderr
    assert "NO MATCH" in proc.stdout
