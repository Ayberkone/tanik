"""Tests for scripts/fetch-samples.sh — no network.

A fake `curl` is put first on PATH: it records every call and writes stub
bytes (raw .gray files get exactly width*height bytes, like NIST's). The
real script then runs end-to-end, so these tests cover the destination
layout, the stdlib .gray -> PNG transcode, idempotency and the size check.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "fetch-samples.sh"

# Same dimensions as FP_SPECS in the script (from minexiii_validation_data.h).
GRAY_SIZES = {
    "a001_02.gray": (329, 503),
    "a001_03.gray": (332, 533),
    "a002_02.gray": (341, 519),
    "a002_07.gray": (355, 535),
}

FAKE_CURL = r'''#!/usr/bin/env python3
import os, sys
args = sys.argv[1:]
dest = args[args.index("-o") + 1]
url = args[-1]
with open(os.environ["FAKE_CURL_LOG"], "a") as log:
    log.write(url + "\n")
if os.environ.get("FAKE_CURL_FAIL"):
    sys.exit(22)
name = url.rsplit("/", 1)[-1]
sizes = {SIZES}
short = int(os.environ.get("FAKE_CURL_SHORT", "0"))
if name in sizes:
    w, h = sizes[name]
    data = bytes((x * 7) % 256 for x in range(w * h - short))
else:
    data = b"\x89PNG\r\n\x1a\nstub"
open(dest, "wb").write(data)
'''


def _bash_available() -> bool:
    return shutil.which("bash") is not None


pytestmark = pytest.mark.skipif(not _bash_available(), reason="bash not available")


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    curl = bin_dir / "curl"
    curl.write_text(FAKE_CURL.replace("{SIZES}", repr(GRAY_SIZES)))
    curl.chmod(curl.stat().st_mode | stat.S_IEXEC)
    # python3 must resolve for both the fake curl and the script's transcode.
    py_dir = Path(sys.executable).parent
    e = dict(os.environ)
    e["PATH"] = f"{bin_dir}{os.pathsep}{py_dir}{os.pathsep}{e.get('PATH', '')}"
    e["SAMPLES_DIR"] = str(tmp_path / "samples")
    e["FAKE_CURL_LOG"] = str(tmp_path / "curl.log")
    for k in ("FAKE_CURL_FAIL", "FAKE_CURL_SHORT"):
        e.pop(k, None)
    return e


def _run(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60
    )


def _calls(env: dict[str, str]) -> list[str]:
    log = Path(env["FAKE_CURL_LOG"])
    return log.read_text().splitlines() if log.exists() else []


def test_script_syntax() -> None:
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0


def test_fetches_into_samples_dir_and_transcodes_prints(env: dict[str, str]) -> None:
    result = _run(env)
    assert result.returncode == 0, result.stderr

    dest = Path(env["SAMPLES_DIR"])
    for name in ("subject1_a.png", "subject1_b.png", "subject2_a.png"):
        assert (dest / "iris" / name).stat().st_size > 0

    expected = {
        "a001_right_index.png": GRAY_SIZES["a001_02.gray"],
        "a001_right_middle.png": GRAY_SIZES["a001_03.gray"],
        "a002_right_index.png": GRAY_SIZES["a002_02.gray"],
        "a002_left_index.png": GRAY_SIZES["a002_07.gray"],
    }
    for name, (w, h) in expected.items():
        img = cv2.imread(str(dest / "fingerprint" / name), cv2.IMREAD_UNCHANGED)
        assert img is not None, f"{name} did not decode as an image"
        assert img.shape == (h, w)
        assert img.dtype == np.uint8
        # Pixel bytes survive the transcode unchanged.
        raw = bytes((x * 7) % 256 for x in range(w * h))
        assert img.tobytes() == raw

    assert len(_calls(env)) == 7
    assert not list(dest.rglob("*.part")), "temporary .part files left behind"
    assert "python -m tanik_inference.cli match" in result.stdout


def test_second_run_downloads_nothing(env: dict[str, str]) -> None:
    assert _run(env).returncode == 0
    first = len(_calls(env))
    second = _run(env)
    assert second.returncode == 0, second.stderr
    assert len(_calls(env)) == first
    assert "got" not in second.stdout and "made" not in second.stdout


def test_download_failure_exits_nonzero(env: dict[str, str]) -> None:
    env["FAKE_CURL_FAIL"] = "1"
    result = _run(env)
    assert result.returncode != 0
    assert not (Path(env["SAMPLES_DIR"]) / "iris" / "subject1_a.png").exists()


def test_wrong_size_raw_print_is_rejected(env: dict[str, str]) -> None:
    env["FAKE_CURL_SHORT"] = "1"
    result = _run(env)
    assert result.returncode != 0
    assert "expected" in result.stderr
    assert not (Path(env["SAMPLES_DIR"]) / "fingerprint" / "a001_right_index.png").exists()
